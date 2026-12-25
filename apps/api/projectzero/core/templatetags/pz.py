# SPDX-License-Identifier: AGPL-3.0-only

from django import template
from django.utils.html import format_html

from projectzero.core import branding, hooks, i18n
from projectzero.core.i18n import LOCALES, catalogue, current_locale, locale_of
from plane.db.models import User

register = template.Library()


def text(key, locale, **params):
    """Text of the catalogue as HTML. Values are escaped, and isolated so a name in the other script stays in order."""
    feature, name = key.split(".", 1)
    values = {name: format_html("<bdi>{}</bdi>", value) for name, value in params.items()}
    return format_html(catalogue(locale, feature)[name], product=branding.current().product_name, **values)


@register.simple_tag(takes_context=True)
def pz_email(context):
    """Sets `locale`, `dir`, `align`, `address`, `brand` and `logo_cid` for an email. `base.html` calls it first.

    Plane's tasks pass no language, so it is the language of the account the email is sent to.
    """
    address = context.get("email") or (context.get("receiver") or {}).get("email")
    locale = context.get("locale")
    if locale not in LOCALES:
        locale = locale_of(User.objects.filter(email=address).first() if address else None)
    rtl = locale == "ar"
    brand = branding.current()
    context.update(
        {
            "locale": locale,
            "dir": "rtl" if rtl else "ltr",
            "align": "right" if rtl else "left",
            "address": address,
            "brand": brand,
            "logo_cid": branding.LOGO_CID if branding.mail_logo(brand) else None,
        }
    )
    return ""


@register.simple_tag(takes_context=True)
def pz_t(context, key, **params):
    return text(key, context.get("locale") or current_locale(), **params)


# What Plane's activity log calls a field. Fields that are in neither list are reported without their values: those
# values are addresses or long texts, or Plane added the field later.
ONE_VALUE = {"name", "state", "priority", "start_date", "target_date", "parent", "cycles", "modules"}
MANY_VALUES = {"assignees", "labels", "blocking", "blocked_by", "duplicate", "relates_to"}
# What may have an Arabic name of its own: its kind, and what chooses between the two names.
SECOND_NAMES = {"state": ("state", i18n.state_name), "labels": ("label", i18n.label)}
WITHOUT_VALUES = {"description", "link", "attachment", "None"}


def _values(change, side):
    return [value for value in change.get(side, []) if value and value != "None"]


@register.simple_tag(takes_context=True)
def pz_changes(context, changes):
    """One sentence for each change that Plane's notification task collected."""
    locale = context["locale"]
    comma = "، " if locale == "ar" else ", "
    lines = []
    for field, change in changes.items():
        if field not in ONE_VALUE | MANY_VALUES:
            name = field if field in WITHOUT_VALUES else "other"
            lines.append(text(f"emails.changed_{name.lower()}", locale))
            continue
        label = text(f"emails.field_{field}", locale)
        old, new = _values(change, "old_value"), _values(change, "new_value")
        if field == "priority":
            old, new = ([text(f"emails.priority_{value}", locale) for value in side] for side in (old, new))
        if field in SECOND_NAMES:
            kind, choose = SECOND_NAMES[field]
            arabic = hooks.call("second_names_by_name", kind, context.get("project_id"), old + new, default={})
            old, new = ([choose(value, arabic.get(value, ""), locale) for value in side] for side in (old, new))
        if field in MANY_VALUES:
            if new:
                lines.append(text("emails.added", locale, field=label, new=comma.join(new)))
            if old:
                lines.append(text("emails.removed", locale, field=label, old=comma.join(old)))
        elif new and old:
            lines.append(text("emails.replaced", locale, field=label, new=new[-1], old=old[0]))
        elif new:
            lines.append(text("emails.set", locale, field=label, new=new[-1]))
        elif old:
            lines.append(text("emails.cleared", locale, field=label, old=old[0]))
    return lines
