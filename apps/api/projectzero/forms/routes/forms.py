# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.forms.views_answers import (
    AnswerCountView,
    AnswerFileView,
    AnswersExportView,
    AnswersView,
    AnswerView,
    SummaryView,
)
from projectzero.forms.views_forms import (
    ExamplesView,
    FormCopyView,
    FormInviteView,
    FormPicturesView,
    FormPictureView,
    FormPublishView,
    FormRemindView,
    FormsView,
    FormView,
    OrgFormsView,
)
from projectzero.forms.views_public import ChallengeView, PublicFormView, PublicPictureView, SendFileView, SendView

ONE = "forms/<uuid:form_id>/"
# Short, because people read it aloud.
PUBLIC = "f/<str:form_key>/"

pz_urlpatterns = [
    pz_path("forms/", FormsView.as_view(), "forms"),
    pz_path("forms/examples/", ExamplesView.as_view(), "form-examples", returns_data=False),
    pz_path("settings/forms/", OrgFormsView.as_view(), "form-settings", returns_data=False),
    pz_path(ONE, FormView.as_view(), "form"),
    pz_path(f"{ONE}copy/", FormCopyView.as_view(), "form-copy"),
    pz_path(f"{ONE}publish/", FormPublishView.as_view(), "form-publish"),
    pz_path(f"{ONE}invite/", FormInviteView.as_view(), "form-invite"),
    pz_path(f"{ONE}remind/", FormRemindView.as_view(), "form-remind"),
    pz_path(f"{ONE}pictures/", FormPicturesView.as_view(), "form-pictures"),
    pz_path(f"{ONE}pictures/<uuid:picture_id>/", FormPictureView.as_view(), "form-picture"),
    pz_path(f"{ONE}summary/", SummaryView.as_view(), "form-summary"),
    pz_path(f"{ONE}count/", AnswerCountView.as_view(), "form-answer-count"),
    pz_path(f"{ONE}answers/", AnswersView.as_view(), "form-answers"),
    pz_path(f"{ONE}answers/export/", AnswersExportView.as_view(), "form-answers-export"),
    pz_path(f"{ONE}answers/<uuid:answer_id>/", AnswerView.as_view(), "form-answer"),
    pz_path(f"{ONE}files/<uuid:file_id>/", AnswerFileView.as_view(), "form-file"),
    pz_path(PUBLIC, PublicFormView.as_view(), "public-form"),
    pz_path(f"{PUBLIC}challenge/", ChallengeView.as_view(), "public-form-challenge"),
    pz_path(f"{PUBLIC}answers/", SendView.as_view(), "public-form-answers"),
    pz_path(f"{PUBLIC}files/", SendFileView.as_view(), "public-form-files"),
    pz_path(f"{PUBLIC}pictures/<uuid:picture_id>/", PublicPictureView.as_view(), "public-form-picture"),
]
