"""Tests for the deterministic pin-table parser.

The grid tests build a small PDF that reproduces the failure seen in the
RP2350 datasheet: a continuation page on which the F0 column is empty in every
row, which the markdown renderer collapses so that every later cell shifts one
column left. Parsing by header geometry must not do that.
"""
from __future__ import annotations

import re

import pymupdf
import pytest

from pcb_tool_pdf_extract.pin_tables import (
    Grid,
    PinTableError,
    agree,
    pages_label,
    parse_figure,
    parse_grid,
    parse_pin_lists,
)
from pcb_tool_pdf_extract.render_md import render_pin_functions

SELECTORS = ["F0", "F1", "F2"]
LEFTS = [70, 110, 170, 240]          # GPIO, F0, F1, F2


def _page(doc, rows, header: bool, shift: float = 0.0):
    page = doc.new_page(width=400, height=400)
    y = 60
    if header:
        for x, text in zip(LEFTS, ["GPIO", *SELECTORS]):
            page.insert_text((x, y), text, fontsize=8)
    y += 6
    page.draw_line((60, y), (380, y))
    for cells in rows:
        for x, text in zip(LEFTS, cells):
            if text:
                page.insert_text((x + shift, y + 12), text, fontsize=8)
        y += 18
        page.draw_line((60, y), (380, y))
    page.insert_text((70, y + 30), "Table 4. descriptions", fontsize=8)


def _doc(shift: float = 0.0):
    doc = pymupdf.open()
    _page(doc, [["0", "", "SPI0 RX", "UART0 TX"],
                ["1", "HSTX", "SPI0 CSn", "UART0 RX"]], header=True)
    _page(doc, [["2", "", "SPI0 SCK", "UART0 CTS"],
                ["3", "", "", "UART0 RTS"]], header=False, shift=shift)
    return doc


def test_grid_keeps_columns_when_a_page_has_an_empty_column() -> None:
    grid = parse_grid(_doc(), "T", [1, 2], "GPIO", SELECTORS, re.compile(r"\d+"))
    assert grid.rows == {
        "0": {"F1": "SPI0 RX", "F2": "UART0 TX"},
        "1": {"F0": "HSTX", "F1": "SPI0 CSn", "F2": "UART0 RX"},
        "2": {"F1": "SPI0 SCK", "F2": "UART0 CTS"},
        "3": {"F2": "UART0 RTS"},
    }


def test_grid_refuses_text_off_the_column_edges() -> None:
    with pytest.raises(PinTableError, match="column edge"):
        parse_grid(_doc(shift=15), "T", [1, 2], "GPIO", SELECTORS, re.compile(r"\d+"))


def test_grid_without_header_fails() -> None:
    with pytest.raises(PinTableError, match="header"):
        parse_grid(_doc(), "T", [2], "GPIO", SELECTORS, re.compile(r"\d+"))


def test_agree_reports_cell_and_row_differences() -> None:
    a = Grid("A", [1], {"0": {"F1": "SPI0 RX"}, "1": {"F1": "SPI0 CSn"}})
    b = Grid("B", [2], {"0": {"F1": "SPI1 RX"}})
    problems = agree([a, b])
    assert any("row 0 F1" in p and "SPI1 RX" in p for p in problems)
    assert any("row 1 missing from B" in p for p in problems)
    assert agree([a, Grid("C", [3], dict(a.rows))]) == []


PIN_LIST_PAGES = {
    1: "\n".join([
        "|**Name**|**QFN-60**<br>**Number**|**QFN-80**<br>**Number**|**Type**|",
        "|---|---|---|---|",
        "|GPIO0|2|77|Digital IO (FT)|",
        "|GPIO26_ADC0|40|-|Digital IO /<br>Analogue|",
    ]),
    # A continuation page: the first data row was promoted to a header.
    2: "\n".join([
        "|GPIO40_ADC0|-|49|Digital IO /<br>Analogue|",
        "|---|---|---|---|",
        "|GPIO41_ADC1|-|52|Digital IO /<br>Analogue|",
        "|**Name**|**QFN-60 Number(s)**|**QFN-80 Number(s)**|**Description**|",
        "|IOVDD|1, 11|5, 15|IO supply|",
        "|||`XIN` may also be||",
    ]),
}


def test_pin_lists_read_multi_number_cells_and_continuations() -> None:
    lists = parse_pin_lists(PIN_LIST_PAGES, [1, 2],
                            {"QFN-60": "QFN-60 Number", "QFN-80": "QFN-80 Number"})
    qfn80 = {row["pin"]: row["name"] for row in lists["QFN-80"]}
    # GPIO40_ADC0 was promoted to a header on page 2; the previous page's
    # header still applies, so the row is recovered.
    assert qfn80 == {77: "GPIO0", 49: "GPIO40_ADC0", 52: "GPIO41_ADC1",
                     5: "IOVDD", 15: "IOVDD"}
    qfn60 = {row["pin"]: row["name"] for row in lists["QFN-60"]}
    assert qfn60 == {2: "GPIO0", 40: "GPIO26_ADC0", 1: "IOVDD", 11: "IOVDD"}


def test_pin_lists_skip_rows_before_any_header() -> None:
    # With no earlier header to borrow, the promoted row cannot be read and is
    # dropped - the per-pin completeness check in `build` reports the gap.
    lists = parse_pin_lists(PIN_LIST_PAGES, [2], {"QFN-80": "QFN-80 Number"})
    assert lists["QFN-80"][0]["name"] == "IOVDD"


FIGURE = ("<!-- Start of picture text -->\n"
          "8 7<br>A 1 6 F<br>B 2 GND 5 E<br>3 4<br>H G<br>C D<br>"
          "<!-- End of picture text -->")


def test_figure_offers_both_edge_assignments() -> None:
    first, second = parse_figure(FIGURE, 8)
    assert first[1] == second[1] == "A" and first[6] == "F" and first[5] == "E"
    assert (first[8], first[3]) == ("H", "C")
    assert (second[8], second[3]) == ("C", "H")


def test_pages_label_gives_pdf_and_printed_numbers() -> None:
    assert pages_label([18, 19, 20]) == "PDF pages 18-20 (printed 17-19)"
    assert pages_label([1332]) == "PDF page 1332 (printed 1331)"


def test_render_collapses_repeated_notes_into_footnotes() -> None:
    table = {"package": "QFN-80", "parts": ["X"], "method": "parsed",
             "source": "doc; functions: T3", "selectors": ["F1"],
             "pins": [{"pin": 2, "name": "GPIO1", "gpio": 1, "functions": {"F1": "B"},
                       "notes": ["erratum"]},
                      {"pin": 1, "name": "GPIO0", "gpio": 0, "functions": {"F1": "A"},
                       "notes": ["erratum"]}]}
    text = "\n".join(render_pin_functions([table]))
    assert text.count("erratum") == 1
    assert text.index("| 1 | GPIO0") < text.index("| 2 | GPIO1")
    assert "- **Source**: functions: T3" in text
