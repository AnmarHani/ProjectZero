# SPDX-License-Identifier: AGPL-3.0-only

import secrets
import uuid

from django.db import models

from projectzero.core.models import PzModel

ORG_FORMS_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


def new_key():
    """The part of the public address that nobody can guess."""
    return secrets.token_urlsafe(16)


class Form(PzModel):
    """Questions for many people. What they see is the live version; `draft` is what its editors work on."""

    class State(models.TextChoices):
        DRAFT = "draft"
        OPEN = "open"
        CLOSED = "closed"

    # The title in the draft, for lists and notices.
    name = models.CharField(max_length=300, blank=True, default="")
    owner = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    # Who may change it, and who may read the answers. Editors read them too.
    edit_audience = models.ForeignKey("pz_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    read_audience = models.ForeignKey("pz_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    # Who may answer, when `settings["who"]` is "chosen", and who was invited, whoever may answer.
    audience = models.ForeignKey("pz_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    invited = models.ForeignKey("pz_org.Audience", null=True, on_delete=models.SET_NULL, related_name="+")
    # Checked by `projectzero.forms.sharing` and in force at once, unlike the draft.
    settings = models.JSONField(default=dict)
    # Checked by `projectzero.forms.definition`.
    draft = models.JSONField(default=dict)
    # Grows with every change of the draft, so that a window that saves late can tell.
    revision = models.PositiveIntegerField(default=1)
    live = models.ForeignKey("pz_forms.Version", null=True, on_delete=models.SET_NULL, related_name="+")
    key = models.CharField(max_length=43, unique=True, default=new_key)
    state = models.CharField(max_length=6, choices=State.choices, default=State.DRAFT)
    # The result of a quiz that is shown later has been shown.
    results_shown = models.BooleanField(default=False)
    reminded_at = models.DateTimeField(null=True)
    # The last day whose answers its owner was told of.
    told_on = models.DateField(null=True)

    class Meta:
        db_table = "pz_form_form"


class Version(PzModel):
    """What people saw when they answered. Never changed."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    definition = models.JSONField()

    class Meta:
        db_table = "pz_form_version"
        constraints = [models.UniqueConstraint(fields=["form", "number"], name="pz_form_version_number_once")]


class Answer(models.Model):
    """What one person sent. Of an anonymous one only the day is known: no person, no hour, nothing else.

    It has none of the times that our other tables have, and its random ID says nothing about the order.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="answers")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="+")
    person = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    anonymous = models.BooleanField(default=False)
    # Counted, and not shown yet, see `summary.let_go`.
    held = models.BooleanField(default=False)
    # {ID of the question: its answer}, checked by `projectzero.forms.values`.
    values = models.JSONField(default=dict)
    score = models.PositiveIntegerField(null=True)
    day = models.DateField()
    sent_at = models.DateTimeField(null=True)
    changed_at = models.DateTimeField(null=True)
    # How long it took.
    seconds = models.PositiveIntegerField(null=True)

    class Meta:
        db_table = "pz_form_answer"
        indexes = [
            models.Index(fields=["form", "day"], name="pz_form_answer_day"),
            models.Index(fields=["form", "person"], name="pz_form_answer_person"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(anonymous=False)
                | models.Q(anonymous=True, person=None, sent_at=None, changed_at=None, seconds=None),
                name="pz_form_answer_anonymous",
            )
        ]


class Answered(models.Model):
    """Who has answered an anonymous form that takes one answer from each person.

    One row for the whole form, sorted by ID. A row for each person would stand in the order of the answers.
    """

    form = models.OneToOneField(Form, primary_key=True, on_delete=models.CASCADE, related_name="+")
    people = models.JSONField(default=list)

    class Meta:
        db_table = "pz_form_answered"


class AnswerFile(PzModel):
    """A file for a question. Until the answer is sent it belongs to the person alone."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="files")
    question = models.CharField(max_length=24)
    person = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    answer = models.ForeignKey(Answer, null=True, on_delete=models.CASCADE, related_name="files")
    asset = models.ForeignKey("db.FileAsset", on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=255)

    class Meta:
        db_table = "pz_form_answer_file"


class Picture(PzModel):
    """A picture in a section."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="pictures")
    asset = models.ForeignKey("db.FileAsset", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "pz_form_picture"


class OrgForms(PzModel):
    """What the organization allows. One row."""

    id = models.UUIDField(primary_key=True, default=ORG_FORMS_ID, editable=False)
    public_forms = models.BooleanField(default=True)

    class Meta:
        db_table = "pz_form_org"
        constraints = [models.CheckConstraint(condition=models.Q(id=ORG_FORMS_ID), name="pz_form_org_one_row")]

    @classmethod
    def get(cls):
        return cls.objects.filter(id=ORG_FORMS_ID).first() or cls()
