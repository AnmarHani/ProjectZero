# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Every project a person may open on one page: its health, progress, dates, budget, manager and clients.

The health is suggested from the dates and, for those who may see it, the money. Whoever manages the project can say
something else, with a reason that everybody who may open the project reads."""

from collections import defaultdict
from typing import NamedTuple

from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, Max, Min, OuterRef, Q
from django.utils import timezone

from projectzero.core import audit, by_token, i18n, zones
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_MANAGE, PROJECT_MONEY_READ
from projectzero.items import exports
from projectzero.items.field_models import ItemType
from projectzero.org import access
from projectzero.org.access import scoped
from projectzero.org.models import ProjectPlace
from projectzero.proj.budgets import visible_budgets
from projectzero.proj.client_models import ClientProject
from projectzero.proj.report_models import Health, OverviewView
from projectzero.proj.tpl.answers import day

ON_TRACK, AT_RISK, LATE = Health.Status.ON_TRACK, Health.Status.AT_RISK, Health.Status.LATE
MOST_VIEWS = 30
# At risk from this share of the open tasks being late, and from this share of the budget when the work is behind it.
LATE_SHARE, SPENT_SHARE = 0.1, 0.8

audit.register_action("project.health_changed", "project", keys=("status",))


class Work(NamedTuple):
    """Of the tasks of a project that the person may open. Cancelled ones do not count."""

    total: int = 0
    done: int = 0
    late: int = 0
    late_milestones: int = 0
    starts: object = None
    ends: object = None


class Money(NamedTuple):
    amount: object
    spent: object
    currency: str

    @property
    def share(self):
        return float(self.spent / self.amount) if self.amount else None


def is_milestone():
    return Exists(ItemType.objects.filter(issue_type_id=OuterRef("type_id"), is_milestone=True))


def open_projects(user_id):
    """Those the person may open, without archived ones."""
    projects, _ = access.readable(user_id)
    return projects.filter(archived_at=None)


def work_of(user_id, projects, today):
    done = Q(state__group="completed")
    late = Q(target_date__lt=today) & ~done
    rows = (
        scoped.work_items(user_id)
        .queryset.filter(project__in=projects)
        .exclude(state__group="cancelled")
        .annotate(milestone=is_milestone())
        .order_by()
        .values("project_id")
        .annotate(
            total=Count("id", distinct=True),
            done=Count("id", distinct=True, filter=done),
            late=Count("id", distinct=True, filter=late),
            late_milestones=Count("id", distinct=True, filter=late & Q(milestone=True)),
            starts=Min("start_date"),
            first_due=Min("target_date"),
            ends=Max("target_date"),
        )
    )
    return {
        row["project_id"]: Work(
            row["total"],
            row["done"],
            row["late"],
            row["late_milestones"],
            min(filter(None, (row["starts"], row["first_due"])), default=None),
            row["ends"],
        )
        for row in rows
    }


def money_of(user_id, projects):
    rows = visible_budgets(user_id).filter(project__in=projects)
    return {row.project_id: Money(row.amount, row.expense_total + row.labor_total, row.currency) for row in rows}


def suggest(work, money, today):
    """A status and why. No status without a date or a budget to go by."""
    is_open = work.total > work.done
    late, risk = [], []
    if work.late_milestones:
        late.append({"code": "milestone_late", "count": work.late_milestones})
    if is_open and work.ends and work.ends < today:
        late.append({"code": "end_passed", "date": work.ends})
    share = money.share if money else None
    if share is not None and share > 1:
        late.append({"code": "over_budget", "count": round(share * 100)})
    elif share is not None and share >= SPENT_SHARE and (not work.total or share > work.done / work.total):
        risk.append({"code": "budget_ahead", "count": round(share * 100)})
    if work.late and work.late >= LATE_SHARE * (work.total - work.done):
        risk.append({"code": "tasks_late", "count": work.late})
    if late or risk:
        return LATE if late else AT_RISK, late + risk
    if share is None and not (work.total and work.ends):
        return None, [{"code": "nothing_to_go_by"}]
    return ON_TRACK, []


def health_of(work, money, chosen, today):
    suggested, reasons = suggest(work, money, today)
    return {
        "status": chosen.status if chosen else suggested,
        "suggested": suggested,
        "reasons": reasons,
        "chosen": chosen
        and {
            "reason": chosen.reason,
            "by": chosen.chosen_by.display_name if chosen.chosen_by else None,
            "at": chosen.chosen_at,
        },
    }


def rows(user_id, projects):
    """As the page shows them. Money is there only for those who may see it."""
    today = zones.today()
    projects = list(projects.select_related("project_lead").order_by("name", "id"))
    ids = [project.id for project in projects]
    # Projects are for more access tokens than money and clients are.
    work, money = work_of(user_id, ids, today), money_of(user_id, ids) if by_token.allows("time") else {}
    chosen = {row.project_id: row for row in Health.objects.filter(project__in=ids).select_related("chosen_by")}
    clients = defaultdict(list)
    links = ClientProject.objects.filter(project__in=ids if by_token.allows("clients") else [])
    for link in links.select_related("client").order_by("client__name"):
        clients[link.project_id].append({"id": link.client_id, "name": link.client.name})
    manages, sees_money = (
        {place[PROJECT] for place in access.places_with(user_id, permission)}
        for permission in (PROJECT_MANAGE, PROJECT_MONEY_READ)
    )
    result = []
    for project in projects:
        its_work, its_money = work.get(project.id, Work()), money.get(project.id)
        lead = project.project_lead
        result.append(
            {
                "id": project.id,
                "identifier": project.identifier,
                "name": project.name,
                "logo_props": project.logo_props,
                "manager": lead and {"id": lead.id, "name": lead.display_name},
                "clients": clients[project.id],
                "done": its_work.done,
                "total": its_work.total,
                "late": its_work.late,
                "starts": its_work.starts,
                "ends": its_work.ends,
                "health": health_of(its_work, its_money, chosen.get(project.id), today),
                "money": its_money
                and {
                    "amount": str(its_money.amount),
                    "spent": str(its_money.spent),
                    "currency": its_money.currency,
                    "share": its_money.share,
                },
                "can": [
                    *(["set_health"] if project.id in manages else []),
                    *(["see_money"] if project.id in sees_money else []),
                ],
            }
        )
    return result


def overview(user_id):
    """Lists are for routine work without an end, so they are left out."""
    lists = ProjectPlace.objects.filter(kind=ProjectPlace.Kind.LIST).values("project")
    return {
        "results": rows(user_id, open_projects(user_id).exclude(id__in=lists)),
        "views": list(OverviewView.objects.filter(user_id=user_id).values("id", "name", "query")),
    }


def one(user_id, project_id):
    if found := rows(user_id, open_projects(user_id).filter(id=project_id)):
        return found[0]
    raise NotFound()


@transaction.atomic
def choose(actor, project_id, status, reason):
    """What whoever manages the project says. Without a status, the suggestion counts again."""
    if not open_projects(actor.id).filter(id=project_id).exists():
        raise NotFound()
    if not access.can(actor.id, PROJECT_MANAGE, {PROJECT: project_id}):
        raise Refused()
    if not status:
        changed = Health.objects.filter(project_id=project_id).delete()[0]
    else:
        if not reason:
            raise Invalid("reason_needed", {"fields": {"reason": "required"}}, message_key="projects.reason_needed")
        changed = True
        Health.objects.update_or_create(
            project_id=project_id,
            defaults={"status": status, "reason": reason, "chosen_by": actor, "chosen_at": timezone.now()},
        )
    if changed:
        audit.record(
            "project.health_changed",
            actor=actor,
            target_id=project_id,
            project_id=project_id,
            after={"status": status or "suggested"},
        )


def keep_view(user, name, query):
    if OverviewView.objects.filter(user=user).count() >= MOST_VIEWS:
        raise Conflict("too_many_views", message_key="projects.too_many_views")
    try:
        with transaction.atomic():
            view = OverviewView.objects.create(user=user, name=name, query=query)
    except IntegrityError:
        raise Conflict("view_name_taken", message_key="projects.view_name_taken") from None
    return {"id": view.id, "name": view.name, "query": view.query}


def forget_view(user, view_id):
    if not OverviewView.objects.filter(user=user, id=view_id).delete()[0]:
        raise NotFound()


def export(user, project_ids, file_format):
    """The projects of the page in its order, as (bytes, content type, extension)."""
    locale = i18n.locale_of(user)

    def t(key, **params):
        return i18n.t(f"projects.{key}", locale, **params)

    found = {row["id"]: row for row in overview(user.id)["results"]}
    chosen = [found[id] for id in project_ids if id in found]
    with_money = any(row["money"] for row in chosen)
    headers = [t(f"column.{name}") for name in ("id", "name", "health", "why", "progress", "done", "total", "late")]
    headers += [t(f"column.{name}") for name in ("starts", "ends")]
    headers += [t(f"column.{name}") for name in ("budget", "spent", "currency")] if with_money else []
    headers += [t(f"column.{name}") for name in ("manager", "clients")]
    lines = []
    for row in chosen:
        health, money = row["health"], row["money"]
        line = [
            row["identifier"],
            row["name"],
            t(f"health.{health['status'] or 'none'}"),
            health["chosen"]["reason"] if health["chosen"] else reasons_text(health["reasons"], locale),
            exports.Percent(round(100 * row["done"] / row["total"])) if row["total"] else None,
            row["done"],
            row["total"],
            row["late"],
            row["starts"],
            row["ends"],
        ]
        if with_money:
            line += [float(money["amount"]), float(money["spent"]), money["currency"]] if money else [None, None, None]
        line += [row["manager"] and row["manager"]["name"], ", ".join(each["name"] for each in row["clients"])]
        lines.append(line)
    table = exports.Export(name=t("file_name"), headers=headers, rows=lines, locale=locale, count=len(lines))
    return exports.write(table, file_format)


def file_name(user):
    return i18n.t("projects.file_name", i18n.locale_of(user))


def reasons_text(reasons, locale):
    return " ".join(
        i18n.t(
            f"projects.why.{each['code']}",
            locale,
            count=each.get("count", ""),
            date=day(each["date"], locale) if "date" in each else "",
        )
        for each in reasons
    )
