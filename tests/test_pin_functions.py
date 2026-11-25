"""Tests for `schematic.pin_functions`: its place in the mcu contract and its
validation rule."""
from __future__ import annotations

import copy

from pcb_tool_pdf_extract.part_types import BY_NAME
from pcb_tool_pdf_extract.validate_profile import check_pin_functions, validate_profile

TABLE = {
    "package": "QFN-80",
    "parts": ["RP2350B", "RP2354B"],
    "source": "RP2350 datasheet DS-4, Table 3, pages 10-11",
    "method": "parsed",
    "selectors": ["F1", "F2"],
    "pins": [
        {"pin": 1, "name": "GPIO0", "gpio": 0,
         "functions": {"F1": "SPI0 RX", "F2": "UART0 TX"}},
        {"pin": 2, "name": "GPIO1", "gpio": 1, "functions": {"F1": "SPI0 CSn"}},
        {"pin": 3, "name": "IOVDD"},
    ],
}


def _profile(tables: object) -> dict:
    return {
        "component": {"part_number": "RP2350", "manufacturer": "Raspberry Pi",
                      "description": "MCU", "category": "mcu", "package": "QFN-80"},
        "schematic": {"supply": [{"name": "IOVDD", "unit": "V"}],
                      "pinout": [{"pin": 1, "name": "GPIO0"}],
                      "pin_functions": tables},
        "not_in_datasheet": {path: "test" for path in BY_NAME["mcu"].expected},
    }


def test_pin_functions_is_optional_for_mcu_only() -> None:
    assert "schematic.pin_functions" in BY_NAME["mcu"].optional
    for part_type in BY_NAME.values():
        if part_type.name != "mcu":
            assert "schematic.pin_functions" not in (
                *part_type.required, *part_type.expected, *part_type.optional)


def test_sound_table_validates() -> None:
    assert check_pin_functions([TABLE]) == []
    result = validate_profile(_profile([TABLE]))
    assert result.ok, result.errors
    assert not any("pin_functions" in warning for warning in result.warnings)


def test_duplicate_pin_and_gpio_are_errors() -> None:
    table = copy.deepcopy(TABLE)
    table["pins"].append({"pin": 1, "name": "GPIO0", "gpio": 0})
    errors = check_pin_functions([table])
    assert any("pin 1 is listed more than once" in e for e in errors)
    assert any("GPIO0 is listed more than once" in e for e in errors)
    assert not validate_profile(_profile([table])).ok


def test_source_and_method_are_required() -> None:
    table = copy.deepcopy(TABLE)
    del table["source"]
    table["method"] = "guessed"
    errors = check_pin_functions([table])
    assert any(".source is required" in e for e in errors)
    assert any(".method must be one of" in e for e in errors)


def test_selector_not_declared_is_an_error() -> None:
    table = copy.deepcopy(TABLE)
    table["pins"][0]["functions"]["F9"] = "USB VBUS DET"
    assert any("F9" in e for e in check_pin_functions([table]))


def test_one_table_per_package() -> None:
    errors = check_pin_functions([TABLE, copy.deepcopy(TABLE)])
    assert any("more than one table" in e for e in errors)


def test_mcu_schematic_pass_selects_boot_configuration() -> None:
    # schematic.boot_config is expected for an mcu, so the pass must see it.
    assert "boot configuration" in BY_NAME["mcu"].extra_schematic


def test_profiles_with_yaml_dates_hash() -> None:
    import datetime

    from pcb_tool_pdf_extract.hashing import content_sha256

    with_date = {"component": {"datasheet_date": datetime.date(2025, 7, 29)}}
    as_text = {"component": {"datasheet_date": "2025-07-29"}}
    assert content_sha256(with_date) == content_sha256(as_text)


def test_merge_adds_table_parts_as_aliases() -> None:
    from pcb_tool_pdf_extract.pin_tables import merge_into_profile

    qfn60 = {**TABLE, "package": "QFN-60", "parts": ["RP2350A", "RP2354A"]}
    profile = {"component": {"part_number": "RP2350A",
                             "variants": ["RP2354B (QFN-80, stacked flash)"]}}
    merge_into_profile(profile, {"pin_functions": [qfn60, TABLE]})
    assert profile["component"]["aliases"] == ["RP2354A", "RP2350B", "RP2354B"]
    assert profile["component"]["variants"] == ["RP2354B (QFN-80, stacked flash)"]
    assert profile["schematic"]["pin_functions"][1]["package"] == "QFN-80"


def test_wrong_shapes_are_reported_not_raised() -> None:
    assert check_pin_functions({"package": "QFN-80"})
    assert check_pin_functions(["QFN-80"])
    assert check_pin_functions([{**TABLE, "pins": []}])
    assert check_pin_functions([{**TABLE, "pins": [{**TABLE["pins"][0], "gpio": "0"}]}])
