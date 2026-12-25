# SPDX-License-Identifier: AGPL-3.0-only

import io
import zipfile
from datetime import date, datetime

import pytest
from openpyxl import Workbook

from projectzero.core import sheets
from projectzero.core.errors import Invalid


def csv(text, written="utf-8", **options):
    return sheets.read(io.BytesIO(text.encode(written)), **options)


def excel(*rows, book=None):
    book = book or Workbook()
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    out.seek(0)
    return out


def refused(file):
    with pytest.raises(Invalid) as refusal:
        sheets.read(file)
    return refusal.value.code


class TestCsv:
    def test_names_and_rows_with_the_numbers_of_the_file(self):
        sheet = csv("\n Title , Due \nOne,2026-01-02\n\n,\nTwo\n")
        assert sheet.names == ["Title", "Due"]
        assert sheet.rows == [(3, ["One", "2026-01-02"]), (6, ["Two", None])]
        assert (sheet.kind, sheet.encoding, sheet.separator) == ("csv", "utf-8", ",")

    @pytest.mark.parametrize("separator", [",", ";", "\t", "|"])
    def test_the_separator_is_guessed(self, separator):
        text = separator.join(["Title", "Note"]) + "\n" + separator.join(["One", '"a, b; c"']) + "\n"
        sheet = csv(text)
        assert sheet.separator == separator
        assert sheet.rows[0].cells == ["One", "a, b; c"]

    @pytest.mark.parametrize(
        ("encoding", "title", "found"),
        [
            ("utf-8-sig", "مهمة", "utf-8"),
            ("utf-16", "مهمة", "utf-16"),
            ("utf-16-le", "Title مهمة", "utf-16"),
            ("cp1256", "شراء جهاز جديد", "windows-1256"),
            ("cp1252", "Büro für Gäste", "windows-1252"),
        ],
    )
    def test_the_encoding_is_guessed(self, encoding, title, found):
        sheet = csv(f"Title,Due\n{title},2026-01-02\n", encoding)
        assert sheet.encoding == found
        assert sheet.names == ["Title", "Due"]
        assert sheet.rows[0].cells[0] == title

    def test_what_a_person_says_comes_before_the_guess(self):
        sheet = csv("Name;Note\nÜ;x,y\n", "cp1252", encoding="windows-1252", separator=",")
        assert sheet.names == ["Name;Note", ""]
        assert sheet.rows[0].cells == ["Ü;x", "y"]
        assert csv("a,b\n1,2\n", encoding="klingon", separator="x").names == ["a", "b"]

    def test_text_that_looks_like_a_formula_stays_text(self):
        sheet = csv('Title\n=HYPERLINK("http://x.test")\n+1\n-2\n@x\n')
        assert [row.cells[0] for row in sheet.rows] == ['=HYPERLINK("http://x.test")', "+1", "-2", "@x"]


class TestExcel:
    def test_kinds_of_cells(self):
        book = Workbook()
        page = book.active
        page.append(["Title", "Day", "Moment", "Number", "Share", "Yes"])
        page.append([" One ", date(2026, 1, 2), datetime(2026, 1, 2, 9, 30), 0.1 + 0.2, 0.5, True])
        page["B2"].number_format, page["C2"].number_format = "yyyy-mm-dd", "yyyy-mm-dd hh:mm"
        page["E2"].number_format = "0%"
        sheet = sheets.read(excel(book=book))
        assert sheet.kind == "xlsx"
        assert sheet.rows[0].cells == ["One", date(2026, 1, 2), datetime(2026, 1, 2, 9, 30), 0.3, "50%", True]

    def test_the_sheet_can_be_chosen_and_hidden_ones_are_not_offered(self):
        book = Workbook()
        book.active.title = "First"
        book.active.append(["A"])
        for name in ("Second", "Hidden"):
            book.create_sheet(name).append([name])
        book["Hidden"].sheet_state = "hidden"
        assert sheets.read(excel(book=book)).sheets == ["First", "Second"]
        chosen = sheets.read(excel(book=book), sheet="Second")
        assert (chosen.sheet, chosen.names) == ("Second", ["Second"])
        assert sheets.read(excel(book=book), sheet="Hidden").sheet == "First"

    def test_a_formula_is_never_calculated(self):
        """Without a saved result there is nothing to read."""
        sheet = sheets.read(excel(["Title", "Sum"], ["One", "=1+1"]))
        assert sheet.rows[0].cells == ["One", None]

    def test_the_saved_result_of_a_formula(self):
        file = _changed(excel(["Title", "Sum"], ["One", "=1+1"]), b"<v></v>", b"<v>2</v>", b"<v />", b"<v>2</v>")
        assert sheets.read(file).rows[0].cells == ["One", 2]

    def test_an_error_of_excel_is_a_problem(self):
        book = Workbook()
        book.active.append(["Title", "Sum"])
        book.active.append(["One", "#REF!"])
        sheet = sheets.read(excel(book=book))
        assert sheet.rows[0].cells == ["One", None]
        assert sheet.problems == [(2, 1, "cell_error")]


class TestLimits:
    def test_size_rows_and_columns(self, monkeypatch):
        assert refused(io.BytesIO(b"a\n" + b"x\n" * 5001)) == "too_many_rows"
        assert refused(io.BytesIO(b"," * 100 + b"x\n")) == "too_many_columns"
        monkeypatch.setattr(sheets, "MOST_BYTES", 10)
        assert refused(io.BytesIO(b"x" * 11)) == "too_large"

    def test_a_small_file_that_unpacks_to_a_large_one(self):
        file = _changed(excel(["Title"], ["One"]), None, None, extra=b"0" * (101 * 1024 * 1024))
        assert file.getbuffer().nbytes < 1024 * 1024
        assert refused(file) == "too_large_unpacked"

    def test_what_is_no_table(self):
        assert refused(io.BytesIO(b"")) == "empty"
        assert refused(io.BytesIO(b"\n,,\n")) == "empty"
        assert refused(io.BytesIO(b"\xd0\xcf\x11\xe0 old")) == "old_excel"
        assert refused(io.BytesIO(b"PK\x03\x04 broken")) == "unreadable"
        assert refused(io.BytesIO(b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 10)) == "unreadable"
        zipped = io.BytesIO()
        with zipfile.ZipFile(zipped, "w") as package:
            package.writestr("word.xml", "x")
        zipped.seek(0)
        assert refused(zipped) == "unreadable"

    def test_a_text_that_grows_when_it_is_read(self):
        """An entity that stands for itself many times over."""
        bomb = b'<!DOCTYPE x [<!ENTITY a "' + b"a" * 1000 + b'"><!ENTITY b "' + b"&a;" * 1000 + b'"><!ENTITY c "'
        bomb += b"&b;" * 1000 + b'">]>'
        file = _changed(excel(["Title"], ["One"]), b"<worksheet", bomb + b"<worksheet", b">Title<", b">&c;<")
        sheet = None
        try:
            sheet = sheets.read(file)
        except Invalid as refusal:
            assert refusal.code == "unreadable"
        assert sheet is None or len(str(sheet.names)) < 1000


def _changed(file, *swaps, extra=None):
    """The same Excel file with other bytes in its first sheet, or with one more part."""
    out = io.BytesIO()
    with zipfile.ZipFile(file) as old, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new:
        for part in old.namelist():
            data = old.read(part)
            if part == "xl/worksheets/sheet1.xml" and extra is None:
                for before, after in zip(swaps[::2], swaps[1::2]):
                    data = data.replace(before, after)
            new.writestr(part, data)
        if extra is not None:
            new.writestr("xl/media/image1.png", extra)
    out.seek(0)
    return out
