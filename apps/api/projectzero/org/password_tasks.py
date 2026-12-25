# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from plane.bgtasks.forgot_password_task import forgot_password


@shared_task
def send_reset_link(email, site):
    """Looks for the account here and not in the view, which so takes as long for every address."""
    from plane.authentication.views.app.password_management import generate_password_token, with_password

    if user := with_password().filter(email=email).first():
        forgot_password(user.first_name, user.email, *generate_password_token(user), site)
