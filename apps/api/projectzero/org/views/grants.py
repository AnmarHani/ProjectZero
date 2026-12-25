# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import by_token, hooks, i18n
from projectzero.core.errors import NotFound, Refused
from projectzero.core.i18n import t
from projectzero.core.permissions import (
    CATALOGUE,
    DEPARTMENT,
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    ORGANIZATION,
    PROJECT,
    TYPE,
    TYPE_REQUESTS_READ,
)
from projectzero.core.views import PzAPIView
from projectzero.org import audience, changes, departments, grants, people, tree
from projectzero.org.access import limits, machines, places
from projectzero.org.audience import Kind
from projectzero.org.models import Department, DepartmentMember, Grant, Role, Team, TeamMember
from projectzero.org.views.roles import RoleName
from plane.db.models import User

# Keys through which a role lets its holders read requests that others sent. Sending one's own is not among them.
OPENS_REQUESTS = (DEPT_REQUESTS_READ_ALL, DEPT_REQUESTS_RESOLVE, TYPE_REQUESTS_READ)


class Place(serializers.Field):
    def to_internal_value(self, value):
        return places.given(value)

    def to_representation(self, place):
        return place


class Where(serializers.Serializer):
    place = Place()


class Entry(serializers.Serializer):
    """One line of an audience, as `audience.make` takes it. Shown with a `label`."""

    kind = serializers.ChoiceField(Kind.choices)
    id = serializers.UUIDField(required=False)

    def validate(self, entry):
        if entry["kind"] == Kind.EVERYONE:
            return entry
        rows = {Kind.PERSON: self._people(), Kind.TEAM: Team.objects, Kind.DEPARTMENT: Department.objects}
        if "id" not in entry or not rows[entry["kind"]].filter(id=entry["id"]).exists():
            raise serializers.ValidationError("Nobody has this ID", code="does_not_exist")
        return entry

    def _people(self):
        return people.active()

    def to_representation(self, entry):
        if entry.kind == Kind.EVERYONE:
            return {"kind": entry.kind, "label": t("access.everyone")}
        found = entry.user or entry.team or entry.department
        label = found.display_name if entry.user else found.label
        shown = {"kind": entry.kind, "id": found.id, "label": label}
        return shown | {"service_account": True} if entry.user and entry.user.is_bot else shown


class Holder(Entry):
    """Who gets a role. For those who manage service accounts also one of these. For others there is none."""

    def _people(self):
        if by_token.current() or not machines.manages(self.context["request"].user.id):
            return people.active()
        account = Q(pz_service_account__isnull=False, pz_service_account__deleted_at=None)
        return User.objects.filter(Q(is_active=True, is_bot=False) | account)


class Reason(serializers.Serializer):
    reason = serializers.CharField(allow_blank=True, required=False)


class NewGrant(Reason):
    role = serializers.PrimaryKeyRelatedField(queryset=Role.objects.all())
    audience = Holder(many=True, allow_empty=False)


class OtherRole(Reason):
    role = serializers.PrimaryKeyRelatedField(queryset=Role.objects.all())


class GrantedBy(serializers.Serializer):
    id = serializers.UUIDField()
    display_name = serializers.CharField()


class GrantRow(serializers.Serializer):
    """A grant as Plane's list of a project's members shows it, with `?audiences=true`."""

    id = serializers.UUIDField()
    role = RoleName()
    audience = Entry(source="audience.entries", many=True)
    place = Place()
    by = GrantedBy(source="created_by")
    since = serializers.DateTimeField(source="created_at")


class GrantsView(PzAPIView):
    """ "People and roles" of one place: who has which role here and where it comes from."""

    access_rule = "custom"

    def get(self, request):
        """With `?for=service_account`, `roles` holds those that the caller may give to one."""
        place = self._place(request.query_params)
        return Response(_answer(request.user, place, request.query_params.get("for") == "service_account"))

    def post(self, request):
        place = self._place(request.data)
        body = NewGrant(data=request.data, context={"request": request})
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user, wanted.get("reason")) as ch:
            grant = grants.grant(ch, wanted["role"], audience.make(wanted["audience"]), place)
        return Response(_row_of(grant), status=201)

    def _place(self, values):
        """Refused before anything else is looked at, so the answer does not tell what exists. Only for those who
        decide there: the rows name teams and departments that a reader of a project may not know."""
        where = Where(data=values)
        where.is_valid(raise_exception=True)
        place = where.validated_data["place"]
        if not limits.may_decide(self.request.user.id, place):
            raise Refused()
        if not places.exists(place):
            raise NotFound()
        return place


class GrantView(PzAPIView):
    access_rule = "custom"

    def patch(self, request, grant_id):
        body = OtherRole(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user, body.validated_data.get("reason")) as ch:
            grant = self._grant(grant_id)
            grant = grants.change_role(ch, grant, body.validated_data["role"])
        return Response(_row_of(grant))

    def delete(self, request, grant_id):
        body = Reason(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user, body.validated_data.get("reason")) as ch:
            grants.revoke(ch, self._grant(grant_id))
        return Response(status=204)

    def _grant(self, grant_id):
        grant = get_object_or_404(Grant.objects.select_for_update(), id=grant_id, revoked_at=None)
        if not limits.may_decide(self.request.user.id, grant.place):
            raise NotFound()
        if by_token.current() and grant.audience.entries.filter(user__pz_service_account__isnull=False).exists():
            raise NotFound()
        return grant


def _row_of(grant):
    """A grant that the caller just gave or changed, as a row of the list."""
    return _rows([(grants.with_names(Grant.objects).get(id=grant.id), "here", None)], True)[0]


def _answer(user, place, for_service_account=False):
    """The place with those above it, what the caller may do here, and the rows: here, default, above, step."""
    locale = i18n.current_locale()
    chain = places.chain(place)
    names = places.names([places.key(spot) for spot in chain], locale)
    known = _found_in_tree(user.id)
    known |= {
        (DEPARTMENT, str(spot[DEPARTMENT])) for spot in chain if DEPARTMENT in spot and limits.may_decide(user.id, spot)
    }
    shown = [_shown(spot, names, known) for spot in chain]
    decides = limits.may_decide(user.id, place)
    live = Grant.objects.filter(revoked_at=None)
    here = list(grants.with_names(live.filter(**Grant.columns(place))))
    kind = shown[0]["kind"]
    default = [grant for grant in here if kind == DEPARTMENT and departments.is_default(grant)]
    found = [(grant, "here", None) for grant in here if grant not in default]
    found += [(grant, "default", None) for grant in default]
    for spot, label in zip(chain[1:], shown[1:]):
        found += [(grant, "above", label) for grant in grants.with_names(live.filter(**Grant.columns(spot)))]
    results = _rows(found, decides, user.id)
    if kind == TYPE:
        results += hooks.call("approver_rows", place[TYPE], locale, default=[])
    return {
        "place": shown[0] | {"above": shown[1:]},
        "can": ["give"] if decides else [],
        "roles": _roles(user, place, locale, for_service_account) if decides else [],
        "results": results,
    }


def _shown(place, names, known):
    """Named only if the caller finds it in the tree, or decides about access to the whole department. Who decides
    about a project from above, as an org admin, is not told which project or folder it is."""
    kind, id = places.key(place)
    if kind == ORGANIZATION:
        return {"kind": kind, "id": None, "label": names.get((kind, id))}
    return {"kind": kind, "id": id, "label": names.get((kind, id)) if (kind, str(id)) in known else None}


def _found_in_tree(user_id):
    """(kind, ID as text) of every place in the person's tree."""
    answer, found = tree.of(user_id), set()

    def walk(nodes):
        for node in nodes:
            found.add((PROJECT if node["kind"] == "list" else node["kind"], str(node["id"])))
            walk(node.get("children", ()))

    for department in answer["departments"]:
        found.add((DEPARTMENT, str(department["id"])))
        walk(department["children"])
    walk(answer["projects"])
    return found


def _roles(user, place, locale, for_service_account):
    """Those the caller may give here, each with what it means on this kind of place."""
    [kind] = place
    texts = i18n.catalogue(locale, "access")
    return [
        RoleName(role).data | {"meaning": texts.get(f"meaning.{role.key}.{kind}") or texts["meaning.custom"]}
        for role in Role.objects.labelled(locale)
        if limits.may_give(user.id, role, place)
        and (not for_service_account or machines.may_give(user.id, role, place))
    ]


def _rows(found, decides, user_id=None):
    """`found`: (grant, source, the place it was given on or None). The same few queries for any number of them."""
    entries = [entry for grant, *_ in found for entry in grant.audience.entries.all()]
    sizes = _sizes(entries)
    return [
        {
            "id": grant.id,
            "role": RoleName(grant.role).data,
            "audience": [_entry(entry, sizes) for entry in grant.audience.entries.all()],
            "source": {"kind": source, "place": above, "step": None},
            "can_change": decides
            and source in ("here", "default")
            and (user_id is None or limits.may_change(user_id, grant.role)),
            "opens_requests": _opens_requests(grant),
            "by": grant.created_by and {"id": grant.created_by.id, "display_name": grant.created_by.display_name},
            "since": grant.created_at,
        }
        for grant, source, above in found
    ]


def _opens_requests(grant):
    """Whether the role lets its holders read requests that others sent, from where it was given. A direct key only
    on the type it was given on."""
    keys = set(grant.role.permissions) & set(OPENS_REQUESTS)
    return any(not CATALOGUE[key].direct or grant.place_type == TYPE for key in keys)


def _entry(entry, sizes):
    """With the number of active people in it as `detail`, for a team or a department, else None."""
    shown = {"id": None} | Entry(entry).data
    counted = entry.kind in (Kind.TEAM, Kind.DEPARTMENT)
    return shown | {"detail": sizes.get((entry.kind, shown["id"]), 0) if counted else None}


def _sizes(entries):
    found = {}
    for kind, model in ((Kind.TEAM, TeamMember), (Kind.DEPARTMENT, DepartmentMember)):
        ids = [getattr(entry, f"{kind}_id") for entry in entries if entry.kind == kind]
        rows = model.objects.filter(**{f"{kind}__in": ids}, user__in=people.active()).values(kind)
        found |= {(kind, row[kind]): row["size"] for row in rows.annotate(size=Count("id"))}
    return found
