# SPDX-License-Identifier: AGPL-3.0-only

"""A department's home page.

Whoever finds the department in their tree of places may read it, and nobody else: what is not in the tree does not
exist for them. Who may change the department's settings may change it. A pinned Page is shown only to who may open it
in Plane, and nothing counts or hints at the others.
"""

from collections import defaultdict

from projectzero.core import audit, hooks, i18n
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.permissions import DEPARTMENT, PROJECT, PROJECT_READ
from projectzero.org import access, tree
from projectzero.org.access import places
from projectzero.org.models import Department, DepartmentHome, DepartmentLink, DepartmentPin, ProjectPlace
from projectzero.org.models.department_home import MOST_PINS
from plane.db.models import Page, ProjectPage

audit.register_action("department.home_changed", "department", keys=("links", "pins"))

# Plane's level of a guest. A guest of a project that hides its features from guests sees only their own Pages.
GUEST = 5


def read(user_id, department_id):
    """The answer of `GET /api/pz/departments/{id}/home/`."""
    department = tree.find_department(tree.of(user_id), department_id)
    locale = i18n.current_locale()
    home = DepartmentHome.objects.filter(department=department_id).first()
    about = (home.about_en, home.about_ar) if home else ("", "")
    return {
        "department": {key: department[key] for key in ("id", "code", "label")},
        "about": i18n.name(*about, locale),
        "links": [
            {"id": link.id, "title": i18n.name(link.title_en, link.title_ar, locale), "url": link.url}
            for link in DepartmentLink.objects.filter(department=department_id)
        ],
        "pins": [_pin(pin, project) for pin, project in _shown(user_id, department_id)][:MOST_PINS],
        "ask": hooks.call("department_asks", user_id, department_id, default=[]),
        "places": department["children"],
        "can": ["edit"] if "settings" in department["can"] else [],
    }


def replace(ch, department_id, *, about, links, pins):
    """Puts the three parts in place of what is there. A pin that the person may not open, but someone else may, stays
    after theirs: they do not see it, so they cannot have meant to take it away."""
    user_id = ch.actor.id
    if "settings" not in tree.allowed(access.held(user_id), DEPARTMENT, department_id):
        tree.find_department(tree.of(user_id), department_id)
        raise Refused()
    department = Department.objects.filter(id=department_id).first()
    if department is None:
        raise NotFound()

    pins = list(dict.fromkeys(pins))
    theirs = {pin.page_id for pin, _ in _shown(user_id, department_id, pages=pins)}
    for page_id in pins:
        if page_id not in theirs:
            raise Invalid("invalid_pin", {"page": str(page_id)}, message_key="department_home.invalid_pin")
    seen = {pin.page_id for pin, _ in _shown(user_id, department_id)}
    others = [pin.page_id for pin, _ in _pinned(department_id) if pin.page_id not in seen and pin.page_id not in theirs]

    DepartmentHome.objects.update_or_create(
        department=department,
        defaults={"about_en": about.get("en", ""), "about_ar": about.get("ar", ""), "updated_by_id": user_id},
    )
    DepartmentLink.objects.filter(department=department).delete()
    DepartmentLink.objects.bulk_create(
        DepartmentLink(department=department, sort_order=order, **link) for order, link in enumerate(links)
    )
    DepartmentPin.objects.filter(department=department).delete()
    DepartmentPin.objects.bulk_create(
        DepartmentPin(department=department, page_id=page_id, sort_order=order)
        for order, page_id in enumerate([*pins, *others])
    )
    ch.audit(
        "department.home_changed",
        target_id=department.id,
        department_id=department.id,
        after={"links": len(links), "pins": len(pins)},
    )


def _pinned(department_id, pages=None):
    """(pin, the projects of the department that hold its Page) for each pin whose Page is still in the department and
    neither archived nor deleted, in order. With `pages`, those Pages as if they were pinned, for a check before a
    change."""
    projects = places.projects().filter(id__in=ProjectPlace.objects.filter(department=department_id).values("project"))
    if pages is None:
        pins = list(DepartmentPin.objects.filter(department=department_id).select_related("page"))
    else:
        pins = [DepartmentPin(department_id=department_id, page=page) for page in Page.objects.filter(id__in=pages)]
    held_in = defaultdict(list)
    links = ProjectPage.objects.filter(
        project__in=projects,
        page__in=[pin.page_id for pin in pins],
        page__archived_at__isnull=True,
        page__deleted_at__isnull=True,
    ).select_related("project")
    for link in links:
        held_in[link.page_id].append(link.project)
    return [(pin, held_in[pin.page_id]) for pin in pins if held_in[pin.page_id]]


def _shown(user_id, department_id, pages=None):
    """(pin, a project where the person may open its Page) for each pin that they may see."""
    held = access.held(user_id)
    for pin, projects in _pinned(department_id, pages):
        project = next((project for project in projects if _may_open(held, user_id, pin.page, project)), None)
        if project is not None:
            yield pin, project


def _may_open(held, user_id, page, project):
    """Plane's rule for opening a Page, through the person's roles: a public Page of a project they may read, or one of
    their own. A guest of a project that hides its features from guests opens only their own."""
    there = held.get((PROJECT, project.id))
    if there is None or PROJECT_READ not in there.permissions:
        return False
    own = page.owned_by_id == user_id
    if there.tier <= GUEST and not project.guest_view_all_features:
        return own
    return own or page.access == Page.PUBLIC_ACCESS


def _pin(pin, project):
    page = pin.page
    return {
        "id": pin.id,
        "page": {
            "id": page.id,
            "name": page.name,
            "is_private": page.access != Page.PUBLIC_ACCESS,
            "updated_at": page.updated_at,
            "project": {"id": project.id, "identifier": project.identifier, "label": project.name},
        },
    }
