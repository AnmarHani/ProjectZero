# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q
from django.db.models.functions import Left, Lower

from projectzero.core.models import PzModel
from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT


class Named(PzModel):
    """The two names of `projectzero.org`'s `NamedModel` without its rule that only a change of access writes them."""

    name_en = models.CharField(max_length=255, blank=True, default="")
    name_ar = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        abstract = True


class ItemType(Named):
    """What we add to Plane's `IssueType`, which has no pages or addresses in this edition."""

    class Category(models.TextChoices):
        TASK = "task"
        ISSUE = "issue"
        REQUEST = "request"

    issue_type = models.OneToOneField("db.IssueType", on_delete=models.CASCADE, related_name="+")
    category = models.CharField(max_length=7, choices=Category.choices)
    is_milestone = models.BooleanField(default=False)
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    department = models.ForeignKey("pz_org.Department", null=True, on_delete=models.PROTECT, related_name="+")
    # The name of a type that is built in. It belongs to no project or department, so every project has it.
    key = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        db_table = "pz_items_type"
        constraints = [
            models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_items_type_has_a_name"),
            models.CheckConstraint(
                condition=Q(key="", project__isnull=False, department=None)
                | Q(key="", project=None, department__isnull=False)
                | Q(~Q(key=""), project=None, department=None),
                name="pz_items_type_one_place",
            ),
            models.UniqueConstraint(fields=["key"], condition=~Q(key=""), name="pz_items_type_key_once"),
        ]


class Field(Named):
    """May have no name yet: the form of a request type is saved while it is being written."""

    class Scope(models.TextChoices):
        ORGANIZATION = "organization"
        DEPARTMENT = "department"
        PROJECT = "project"
        TYPE = "type"

    class Type(models.TextChoices):
        TEXT = "text"
        LONG_TEXT = "long_text"
        NUMBER = "number"
        MONEY = "money"
        DATE = "date"
        DATETIME = "datetime"
        DROPDOWN = "dropdown"
        LABELS = "labels"
        PERSON = "person"
        PEOPLE = "people"
        DEPARTMENT = "department"
        EMAIL = "email"
        PHONE = "phone"
        CHECKBOX = "checkbox"
        RATING = "rating"
        PROGRESS = "progress"
        LINK = "link"
        FILE = "file"
        FILES = "files"
        RELATION = "relation"
        FORMULA = "formula"

    scope_type = models.CharField(max_length=12, choices=Scope.choices)
    department = models.ForeignKey("pz_org.Department", null=True, on_delete=models.PROTECT, related_name="+")
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    item_type = models.ForeignKey(ItemType, null=True, on_delete=models.CASCADE, related_name="+")
    type = models.CharField(max_length=10, choices=Type.choices)
    help_en = models.TextField(blank=True, default="")
    help_ar = models.TextField(blank=True, default="")
    required = models.BooleanField(default=False)
    default = models.JSONField(null=True)
    config = models.JSONField(default=dict)
    hidden_at = models.DateTimeField(null=True)
    purge_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_items_field"
        constraints = [
            models.CheckConstraint(
                condition=Q(scope_type="organization", department=None, project=None, item_type=None)
                | Q(scope_type="department", department__isnull=False, project=None, item_type=None)
                | Q(scope_type="project", department=None, project__isnull=False, item_type=None)
                | Q(scope_type="type", department=None, project=None, item_type__isnull=False),
                name="pz_items_field_matches_scope",
            )
        ]

    @property
    def place(self):
        """Where it belongs and where the roles of `FieldRole` are held. For a question, the department that asks it."""
        home = self.item_type or self
        if home.project_id:
            return {PROJECT: home.project_id}
        return {DEPARTMENT: home.department_id} if home.department_id else {ORGANIZATION: True}


class FieldOption(Named):
    field = models.ForeignKey(Field, on_delete=models.CASCADE, related_name="options")
    color = models.CharField(max_length=32, blank=True, default="")
    position = models.PositiveIntegerField(default=0)
    # Never deleted while its field exists, so that older answers stay readable.
    archived = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_field_option"


class FieldRole(PzModel):
    """Who may see and change the values of a field. Without any row, everyone who may read or edit the item.

    Seeing is limited once a row has `can_view`, changing once a row has `can_edit`. Who may change may also see.
    """

    field = models.ForeignKey(Field, on_delete=models.CASCADE, related_name="roles")
    # PROTECT: a field that loses its last row would be open to everyone.
    role = models.ForeignKey("pz_org.Role", on_delete=models.PROTECT, related_name="+")
    can_view = models.BooleanField(default=False)
    can_edit = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_field_role"
        constraints = [models.UniqueConstraint(fields=["field", "role"], name="pz_items_field_role_once")]


def _link(to, on_delete=models.CASCADE, **kwargs):
    """Without Django's own index: the indexes of the value table are listed in its `Meta`."""
    return models.ForeignKey(to, on_delete=on_delete, related_name="+", db_index=False, **kwargs)


def _by(*expressions, name):
    """Also holds the item, so that a grouped total is answered from the index alone."""
    return models.Index("field", *expressions, name=f"pz_items_value_by_{name}", include=["issue"])


class Value(PzModel):
    """One value of a field on one item or client. Read and written only in `projectzero.items.values`."""

    field = _link(Field)
    # Named for queries only, so that a list can join the values of one field (`values.group_key`). Plane walks the
    # named relations of an item when it is deleted, and this one stays out of that walk.
    issue = _link("db.Issue", null=True, related_query_name="pz_value")
    # Becomes a link when the table of clients exists.
    client_id = models.UUIDField(null=True)
    position = models.PositiveIntegerField(default=0)
    value_text = models.TextField(null=True)
    value_number = models.DecimalField(max_digits=20, decimal_places=6, null=True)
    value_date = models.DateField(null=True)
    value_datetime = models.DateTimeField(null=True)
    value_bool = models.BooleanField(null=True)
    # RESTRICT and not PROTECT: a project that is deleted takes its fields, their options and their values with it.
    value_option = _link(FieldOption, models.RESTRICT, null=True)
    value_person = _link("db.User", null=True)
    value_department = _link("pz_org.Department", null=True)
    value_item = _link("db.Issue", null=True)
    value_asset = _link("db.FileAsset", null=True)
    computed = models.BooleanField(default=False)
    error = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        db_table = "pz_items_value"
        constraints = [
            models.CheckConstraint(
                condition=Q(issue__isnull=False, client_id=None) | Q(issue=None, client_id__isnull=False),
                name="pz_items_value_one_owner",
            ),
            models.UniqueConstraint(fields=["field", "issue", "position"], name="pz_items_value_once_per_item"),
            models.UniqueConstraint(fields=["field", "client_id", "position"], name="pz_items_value_once_per_client"),
        ]
        indexes = [
            _by("value_number", name="number"),
            _by("value_date", name="date"),
            _by("value_datetime", name="datetime"),
            _by("value_option", name="option"),
            _by("value_person", name="person"),
            _by("value_department", name="department"),
            _by("value_bool", name="bool"),
            _by("value_item", name="item"),
            _by(Lower(Left("value_text", 64)), name="text"),
            models.Index(fields=["issue", "field"], name="pz_items_value_of_item"),
            models.Index(
                fields=["field", "issue"],
                name="pz_value_by_item_number",
                include=["value_number"],
                condition=Q(position=0, value_number__isnull=False),
            ),
        ]


class Formula(PzModel):
    """What a formula field calculates. `source` is what its author typed; `tree` is what is
    calculated, with fields kept by ID so that a renamed field keeps working. Read and written in `items.formulas`."""

    field = models.OneToOneField(Field, on_delete=models.CASCADE, related_name="formula")
    source = models.TextField()
    tree = models.JSONField()
    # Such as `number`, `money:SAR` or `date`, as `formula.kinds.Type` writes it.
    result_type = models.CharField(max_length=16)
    uses_today = models.BooleanField(default=False)
    uses_children = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_formula"


class FormulaDep(PzModel):
    """A field or a built-in that a formula reads, on the item itself or on its sub-items."""

    formula_field = models.ForeignKey(Field, on_delete=models.CASCADE, related_name="+")
    # A field that is purged takes its rows here with it, and the formula answers `field_gone` until it is corrected.
    dep_field = models.ForeignKey(Field, null=True, on_delete=models.CASCADE, related_name="+")
    dep_builtin = models.CharField(max_length=16, blank=True, default="")
    via_children = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_formula_dep"
        constraints = [
            models.CheckConstraint(
                condition=Q(dep_field__isnull=False, dep_builtin="") | Q(dep_field=None) & ~Q(dep_builtin=""),
                name="pz_items_formula_dep_one_input",
            )
        ]
        indexes = [models.Index(fields=["dep_field"], name="pz_items_formula_dep_by_input")]
