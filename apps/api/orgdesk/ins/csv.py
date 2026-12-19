# SPDX-License-Identifier: AGPL-3.0-only

"""CSV rendering and spreadsheet-safe cell formatting for dashboard cards (FR-20.12)."""

import csv
import io

from orgdesk.core import i18n
from orgdesk.core.errors import Conflict
from plane.utils.csv_utils import sanitize_csv_value


def cell(value):
    """Format one CSV cell so spreadsheet applications treat formula prefixes as plain text."""
    if value is None:
        return ""
    return sanitize_csv_value(value if isinstance(value, str) else str(value))


def render(result, locale):
    """Encode a card `Result` dict as UTF-8 with BOM CSV bytes, or raise `409` on a card error."""
    if result.get("error") is not None:
        code = result["error"]["code"]
        raise Conflict(code, message_key=f"dashboards.card_error.{code}")

    has_combined = result.get("combined") is not None
    headers = [i18n.t("dashboards.csv.group", locale)]
    headers.extend(_measure_header(m) for m in result["measures"])
    if has_combined:
        headers.append(_unit_header(i18n.t("dashboards.csv.combined", locale), result["combined"].get("unit")))
    headers.append(i18n.t("dashboards.csv.empty", locale))

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([cell(header) for header in headers])

    for group in result["groups"]:
        row = [cell(group["label"]), *(cell(val) for val in group["values"])]
        if has_combined:
            row.append(cell(group["combined"]))
        row.append(cell(group["empty_count"]))
        writer.writerow(row)

    total = result["total"]
    total_row = [cell(i18n.t("dashboards.csv.total", locale)), *(cell(val) for val in total["values"])]
    if has_combined:
        total_row.append(cell(total["combined"]))
    total_row.append(cell(total["empty_count"]))
    writer.writerow(total_row)

    # Byte order mark so Excel and LibreOffice open UTF-8 Arabic labels cleanly.
    return out.getvalue().encode("utf-8-sig")


def _measure_header(measure):
    return _unit_header(measure["label"], measure.get("unit"))


def _unit_header(label, unit):
    if unit and f"({unit})" not in label:
        return f"{label} ({unit})"
    return label
