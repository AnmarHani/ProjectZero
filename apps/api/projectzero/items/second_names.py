# SPDX-License-Identifier: AGPL-3.0-only

"""The Arabic names of states, labels and saved views. Plane keeps the primary name for exports and API clients."""

from collections.abc import Mapping

from django.db import transaction
from django.db.models import Manager
from django.db.models.signals import post_delete
from rest_framework import serializers

from projectzero.core import hooks
from projectzero.items.second_name_models import SecondName
from plane.db.models import IssueView, Label, Project, State

KINDS = {"state": State, "label": Label, "view": IssueView}


def kind_of(model):
    return next(kind for kind, known in KINDS.items() if known is model)


def read(kind, ids):
    """{ID: Arabic name} of those that have one."""
    return dict(SecondName.objects.filter(kind=kind, thing_id__in=ids).values_list("thing_id", "name_ar"))


def by_name(kind, project_id, names):
    """{name: Arabic name}, where Plane kept only the name. What was renamed or deleted since then is left out."""
    things = dict(KINDS[kind].objects.filter(project_id=project_id, name__in=names).values_list("pk", "name"))
    return {things[pk]: name_ar for pk, name_ar in read(kind, things).items()}


hooks.register("second_names", read)
hooks.register("second_names_by_name", by_name)


def put(thing, name_ar):
    """Set the Arabic name, or take it away when it is empty. Call it inside the transaction that saves the thing."""
    kind = kind_of(type(thing))
    names = SecondName.objects.filter(kind=kind)
    if not name_ar:
        names.filter(thing_id=thing.pk).delete()
        return
    if kind == "view":
        # View names need not be unique. Rejecting a duplicate would reveal another person's private view.
        names.update_or_create(thing_id=thing.pk, kind=kind, defaults={"name_ar": name_ar})
        return
    # Two managers who type the same name at once wait for each other here.
    Project.objects.select_for_update(no_key=True).filter(pk=thing.project_id).first()
    others = type(thing).objects.filter(project_id=thing.project_id).exclude(pk=thing.pk)
    if names.filter(name_ar__iexact=name_ar, thing_id__in=others.values("pk")).exists():
        raise serializers.ValidationError({"name_ar": ["NAME_ALREADY_EXISTS"]})
    SecondName.objects.update_or_create(kind=kind, thing_id=thing.pk, defaults={"name_ar": name_ar})


class WithSecondName(serializers.ModelSerializer):
    """Put this before the base of a serializer of Plane's, and it reads and writes `name_ar` as well."""

    def get_fields(self):
        name_ar = serializers.CharField(max_length=255, allow_blank=True, required=False, write_only=True)
        return super().get_fields() | {"name_ar": name_ar}

    def to_internal_value(self, data):
        # Plane needs a `name`. If only the Arabic one is given, it becomes that name, and every reader sees it.
        if isinstance(data, Mapping) and data.get("name_ar") and ("name" in data or not self.partial):
            if not str(data.get("name") or "").strip():
                data = dict(data.items()) | {"name": data["name_ar"], "name_ar": ""}
        return super().to_internal_value(data)

    def save(self, **kwargs):
        name_ar = self.validated_data.pop("name_ar", None)
        with transaction.atomic():
            thing = super().save(**kwargs)
            if name_ar is not None:
                put(thing, name_ar)
        return thing

    def to_representation(self, instance):
        names = self.__dict__.setdefault("_second_names", {})
        if instance.pk not in names:
            # The first of a list asks for all of them. With `?expand=labels` the list is a manager.
            things = getattr(self.parent, "instance", None) or [instance]
            ids = [thing.pk for thing in (things.all() if isinstance(things, Manager) else things)]
            names.update(dict.fromkeys(ids, "") | read(kind_of(self.Meta.model), ids))
        return super().to_representation(instance) | {"name_ar": names[instance.pk]}


def _forget(sender, instance, **kwargs):
    SecondName.objects.filter(kind=kind_of(sender), thing_id=instance.pk).delete()


for _model in KINDS.values():
    post_delete.connect(_forget, sender=_model, dispatch_uid="pz_forget_second_name")
