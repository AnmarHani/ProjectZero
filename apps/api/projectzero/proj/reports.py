# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""PDF reports of a project: made in the background, kept with who made them and when, and read by whoever may open the
project."""

import logging

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q

from projectzero.core import audit, by_token, hooks, i18n, jobs, notify, zones
from projectzero.core.errors import Conflict, Invalid, NotFound, PzError, Refused
from projectzero.core.permissions import PROJECT, PROJECT_MANAGE, PROJECT_MONEY_READ, PROJECT_REPORTS_CREATE
from projectzero.ins import dashboard_pdf, dashboards, sources
from projectzero.ins.dashboard_models import Card
from projectzero.org import access
from projectzero.org.tokens import areas
from projectzero.proj import clients, overview
from projectzero.proj.client_models import Client, ClientProject
from projectzero.proj.report_content import Content
from projectzero.proj.report_models import Report
from plane.db.models import FileAsset

log = logging.getLogger(__name__)

JOB, NOTICE = "projects.report", "project.report_ready"
ENTITY_TYPE = "PZ_PROJECT_REPORT"
MOST_REPORTS = 200
notify.register_kind(NOTICE, about_item=False)
audit.register_action("project.report_made", "project", keys=("kind",))
audit.register_action("project.report_deleted", "project", keys=("kind",))


def _project(user_id, project_id):
    if project := overview.open_projects(user_id).filter(id=project_id).first():
        return project
    raise NotFound()


def may_make(user_id, project_id):
    return access.can(user_id, PROJECT_REPORTS_CREATE, {PROJECT: project_id})


def visible(user_id):
    """The reports of the projects that the person may open. One with money is only for those who may see money."""
    rows = Report.objects.filter(project__in=overview.open_projects(user_id)).select_related("made_by", "client")
    sees_money = [place[PROJECT] for place in access.places_with(user_id, PROJECT_MONEY_READ)]
    return rows.filter(~Q(options__money=True) | Q(project__in=sees_money))


def projects_with_some(user_id):
    return sorted(set(visible(user_id).order_by().values_list("project_id", flat=True)))


hooks.register("projects_with_reports", projects_with_some)


def find(user_id, report_id):
    if report := visible(user_id).filter(id=report_id).first():
        return report
    raise NotFound()


def shown(report, user_id):
    may_delete = report.made_by_id == user_id or access.can(user_id, PROJECT_MANAGE, {PROJECT: report.project_id})
    return {
        "id": report.id,
        "project_id": report.project_id,
        "kind": report.kind,
        "title": report.title,
        "state": report.state,
        "locale": report.options["locale"],
        "client": report.client and {"id": report.client.id, "name": report.client.name},
        "made_by": report.made_by and report.made_by.display_name,
        "made_at": report.created_at,
        "file_url": f"/api/pz/reports/{report.id}/file/" if report.asset_id else None,
        "can": [
            *(["make_again"] if may_make(user_id, report.project_id) else []),
            *(["delete"] if may_delete else []),
        ],
    }


def of_project(user_id, project_id):
    """Those of the project, and for whoever makes one what the window needs: its clients, the widgets that can be put
    in, and what the last report of each kind was made with."""
    project = _project(user_id, project_id)
    found = list(visible(user_id).filter(project=project)[:MOST_REPORTS])
    answer = {"results": [shown(report, user_id) for report in found], "can": []}
    if not may_make(user_id, project_id):
        return answer
    last = {}
    for report in found:
        last.setdefault(report.kind, {key: value for key, value in report.options.items() if key != "sources"})
    facts = overview.one(user_id, project_id)
    return answer | {
        "can": ["create", *(["see_money"] if facts["money"] else [])],
        "today": zones.today(),
        "last": last,
        "project": {"name": project.name, "starts": facts["starts"], "ends": facts["ends"], "health": facts["health"]},
        "phases": {"module": project.module_view, "cycle": project.cycle_view, "estimates": bool(project.estimate_id)},
        "clients": clients.of_project(user_id, project_id)["clients"],
    }


def widgets(user_id, project_id):
    """What can be put in under "From your dashboards", by dashboard."""
    _project(user_id, project_id)
    if not may_make(user_id, project_id):
        raise Refused()
    if not by_token.allows("dashboards"):
        return []
    locale = i18n.current_locale()
    boards = dashboards.visible_to(user_id).filter(ready_made_key=None).order_by("name_en", "name_ar")
    result = []
    for board in boards.prefetch_related("cards"):
        cards = sorted(board.cards.all(), key=lambda card: (card.layout["y"], card.layout["x"]))
        cards = [
            card for card in cards if card.kind not in ("text", "group") and sources.is_given(card.spec.get("source"))
        ]
        if cards:
            name = i18n.label(board.name_en, board.name_ar, locale)
            result.append(
                {"name": name, "widgets": [{"id": card.id, "title": card.title, "kind": card.kind} for card in cards]}
            )
    return result


def check(user, project_id, options):
    """`options` as the serializer left them, for a person who may make a report with them."""
    project = _project(user.id, project_id)
    if not may_make(user.id, project_id):
        raise Refused()
    client_id = options["client"]
    if client_id and not ClientProject.objects.filter(project=project, client=client_id).exists():
        raise Invalid("invalid", {"fields": {"client": "invalid_choice"}})
    if options["money"] and not access.can(user.id, PROJECT_MONEY_READ, {PROJECT: project_id}):
        raise Refused()
    known = Card.objects.filter(id__in=options["cards"], dashboard__in=dashboards.visible_to(user.id))
    kept = dict(known.values_list("id", "spec__source"))
    options["cards"] = [id for id in options["cards"] if id in kept]
    # What the file will show. Whoever reads it later with an access token needs the areas of all of it.
    options["sources"] = sorted({source for source in kept.values() if source})
    check_areas(options)
    return project


def check_areas(options):
    """The job that makes the file has all rights of its person, so an access token is asked before it, and again when
    it reads a file that somebody made. For one from before the sources were kept, it needs those of all."""
    if options.get("cards"):
        areas.require(sources.areas_of(options.get("sources", sources.AREAS)))


def draw(user, project, options, *, preview=False):
    """The PDF itself."""
    client = Client.objects.filter(id=options["client"]).select_related("logo").first() if options["client"] else None
    return dashboard_pdf.render(Content(user, project, client, options, preview).model())


@transaction.atomic
def make(user, project_id, options):
    project = check(user, project_id, options)
    if Report.objects.filter(project=project).count() >= MOST_REPORTS:
        raise Conflict("too_many_reports", message_key="reports.too_many")
    report = Report.objects.create(
        project=project,
        client_id=options["client"],
        kind=options["kind"],
        title=options["title"],
        options=stored(options),
        made_by=user,
    )
    audit.record(
        "project.report_made",
        actor=user,
        target_id=project.id,
        project_id=project.id,
        after={"kind": report.kind},
    )
    jobs.enqueue(JOB, {"report_id": str(report.id)})
    return report


def stored(options):
    """As JSON keeps them."""
    return options | {
        "client": options["client"] and str(options["client"]),
        "cards": [str(id) for id in options["cards"]],
        **{key: options[key] and options[key].isoformat() for key in ("from", "to")},
    }


def read_back(options):
    from projectzero.proj.report_views import ReportOptions

    form = ReportOptions(data=options)
    form.is_valid(raise_exception=True)
    return form.validated_data


@jobs.handler(JOB)
def _make(payload):
    report = Report.objects.select_related("project", "made_by").filter(id=payload["report_id"]).first()
    if report is None or report.state != Report.State.WAITING:
        return
    user = report.made_by
    try:
        # Whoever lost their access since then gets no file.
        options = read_back(report.options)
        project = check(user, report.project_id, options)
        pdf = draw(user, project, options)
    except Exception as error:
        job = jobs.current_job()
        if isinstance(error, PzError) and error.status == 502 and job and job.attempts < 3:
            raise  # The live server may be back in a minute.
        log.warning("The report %s could not be made: %s", report.id, error)
        Report.objects.filter(id=report.id).update(state=Report.State.FAILED)
        _tell(report, "failed")
        return
    with transaction.atomic():
        asset = FileAsset.objects.create(
            asset=ContentFile(pdf, name="report.pdf"),
            attributes={"type": "application/pdf"},
            size=len(pdf),
            entity_type=ENTITY_TYPE,
            is_uploaded=True,
        )
        if not Report.objects.filter(id=report.id, state=Report.State.WAITING).update(
            state=Report.State.READY, asset=asset, options=report.options | {"sources": options["sources"]}
        ):
            asset.delete()
            return
        _tell(report, "ready")


def _tell(report, what):
    notify.send(
        NOTICE,
        [report.made_by_id],
        place={PROJECT: report.project_id},
        title_key=f"reports.{what}_title",
        text_key=f"reports.{what}_text",
        params={"title": report.title, "project": report.project.name},
        open={"type": "project_report", "project": str(report.project_id), "id": str(report.id)},
    )


@transaction.atomic
def again(user, report_id):
    """The same report with today's numbers."""
    report = find(user.id, report_id)
    options = read_back(report.options)
    if (
        options["client"]
        and not ClientProject.objects.filter(project=report.project_id, client=options["client"]).exists()
    ):
        options["client"] = None
    return make(user, report.project_id, options)


@transaction.atomic
def delete(user, report_id):
    report = find(user.id, report_id)
    if "delete" not in shown(report, user.id)["can"]:
        raise Refused()
    asset = report.asset_id
    audit.record(
        "project.report_deleted",
        actor=user,
        target_id=report.project_id,
        project_id=report.project_id,
        after={"kind": report.kind},
    )
    report.delete()
    if asset:
        FileAsset.objects.filter(id=asset).delete()
