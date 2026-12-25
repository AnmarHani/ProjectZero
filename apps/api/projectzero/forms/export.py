# SPDX-License-Identifier: AGPL-3.0-only

"""The answers as an Excel or CSV file: one row for each, one column for each question and for each row of a table."""

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.forms import sharing, summary, texts
from projectzero.items import exports

CHUNK = 1000
NUMBERS = ("number", "scale", "stars")


def build(form, filters, file_format, locale):
    if summary.is_hidden(form):
        raise Invalid("too_few", message_key="forms.too_few_to_show")
    found = summary.filtered(form, filters)
    count = found.count()
    if file_format == "xlsx" and count > exports.MOST_ROWS:
        raise Invalid("too_many_rows", {"count": count, "limit": exports.MOST_ROWS}, message_key="forms.too_many_rows")
    settings = sharing.of(form)
    columns = list(_columns(summary.definitions(form)))
    has_score = form.answers.exclude(score=None).exists()
    about = ["day"] if settings["anonymous"] else ["person", "sent"]
    headers = [i18n.t(f"forms.column_{name}", locale) for name in about]
    headers += [i18n.t("forms.column_score", locale)] if has_score else []
    headers += [title for title, _, _ in columns]
    rows = []
    for at in range(0, count, CHUNK):
        answers = list(found[at : at + CHUNK])
        names = texts.names_in(answers)
        rows += [_row(answer, columns, settings, has_score, locale, names) for answer in answers]
    name = form.name or i18n.t("forms.file_name", locale)
    return exports.Export(
        name=name, sheet=i18n.t("forms.sheet_name", locale), headers=headers, rows=rows, locale=locale, count=len(rows)
    )


def _columns(definitions):
    """`(title, item, row of a table or None)`"""
    for item, _ in texts.columns(definitions):
        if item["type"] == "table":
            for row in item["rows"]:
                yield f"{item['title']} [{row['label']}]", item, row["id"]
        else:
            yield item["title"], item, None


def _row(answer, columns, settings, has_score, locale, names):
    about = (
        [answer.day] if settings["anonymous"] else [answer.person.display_name if answer.person else "", answer.sent_at]
    )
    asked = {item["id"]: item for item in answer.version.definition["items"]}
    # With the options as they were called when this person answered.
    cells = [
        _cell(asked.get(item["id"], item), row, answer.values.get(item["id"]), locale, names)
        for _, item, row in columns
    ]
    return about + ([answer.score] if has_score else []) + cells


def _cell(item, row, value, locale, names):
    if value is None:
        return None
    if row:
        return texts.cell(item, value[row], i18n.t("forms.comma", locale)) if row in value else None
    if item["type"] in NUMBERS:
        return value
    return texts.shown(item, value, locale, names)
