"""Tests for the part taxonomy: its contracts, its prompts, and its selection.

The taxonomy is read in three places - chunk selection, prompt assembly and
validation - so these cover each of them, plus the internal consistency that
keeps the three agreeing.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from pcb_tool_pdf_extract.chunking import Chunk, HEADING_TIERS, detect_heading_hint, heading_tier
from pcb_tool_pdf_extract.extract_profile import (
    effective_hints,
    get_pass,
    select_chunks,
    select_for_pass,
    skip_registers_reason,
)
from pcb_tool_pdf_extract.part_types import (
    ALIASES,
    BY_NAME,
    PART_TYPES,
    PART_TYPE_NAMES,
    contract_markdown,
    normalize_category,
    schema_for,
    section_needs,
    taxonomy_markdown,
)
from pcb_tool_pdf_extract.validate_profile import validate_profile

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schema"
CORE_PATH = SCHEMA_DIR / "component_profile_schema.md"


def _chunk(index: int, hint: str, size: int) -> Chunk:
    return Chunk(chunk_id=f"chunk_{index:03d}", page_start=index, page_end=index,
                 heading_hint=hint, text="x" * size)


def _doc(*sections: tuple[str, int]) -> list[Chunk]:
    return [_chunk(i + 1, hint, size) for i, (hint, size) in enumerate(sections)]


# --- taxonomy consistency ---------------------------------------------------

def test_every_part_type_has_a_schema_fragment():
    """A type whose fragment is missing silently loses its own fields."""
    for part_type in PART_TYPES:
        for name in part_type.fragments:
            path = SCHEMA_DIR / "types" / f"{name}.md"
            assert path.is_file(), f"{part_type.name}: missing {path.name}"


def test_section_levels_do_not_overlap():
    """One section, one level - otherwise validation contradicts itself."""
    for part_type in PART_TYPES:
        required, expected, optional = (set(part_type.required),
                                        set(part_type.expected),
                                        set(part_type.optional))
        assert not required & expected, part_type.name
        assert not required & optional, part_type.name
        assert not expected & optional, part_type.name


def test_every_type_requires_a_component_block():
    for part_type in PART_TYPES:
        assert "component" in part_type.required, part_type.name


def test_promoted_headings_are_real_heading_names():
    """A promotion naming a heading the vocabulary cannot produce is dead."""
    for part_type in PART_TYPES:
        for name in part_type.promoted_headings:
            assert name in HEADING_TIERS, f"{part_type.name}: {name!r}"


def test_aliases_point_at_real_types():
    for alias, target in ALIASES.items():
        assert target in BY_NAME, f"{alias} -> {target}"
        assert alias not in BY_NAME, f"{alias} is both a type and an alias"


def test_the_type_a_profile_is_filed_under_is_canonical():
    assert normalize_category("MUX") == "interface"
    assert normalize_category(" SoC ") == "mcu"
    assert normalize_category("MOSFET") == "discrete"
    assert normalize_category("solid state relay") is None, "not a synonym, a subtype"
    assert normalize_category(None) is None
    assert normalize_category("") is None


# --- the failures the taxonomy was rewritten to fix -------------------------

def test_a_mosfet_is_not_required_to_have_a_supply_rail():
    """Three of seven validation failures were this: `passive` required
    `schematic.supply`, so a MOSFET, a connector and a switch failed on a rail
    none of them has. That was a schema defect reported as a data defect."""
    required, expected, _ = section_needs("discrete")
    assert "schematic.supply" not in required
    assert "schematic.supply" not in expected


def test_the_types_that_used_to_land_in_passive_have_their_own():
    for name in ("discrete", "connector", "electromechanical", "memory",
                 "display", "clock", "logic"):
        assert name in PART_TYPE_NAMES


# --- validation -------------------------------------------------------------

def _profile(category: str, **blocks) -> dict:
    component = {"part_number": "X1", "manufacturer": "Acme",
                 "description": "a part", "category": category, "package": "SOT-23"}
    return {"component": component, **blocks}


def test_a_declared_absence_satisfies_an_expected_section():
    """The distinction the whole three-level contract exists for: a fixed LDO
    has no feedback network, and saying so is a valid answer."""
    profile = _profile(
        "power",
        schematic={"supply": [{"rail": "VIN", "min": 2.5, "max": 6.0, "unit": "V"}],
                   "pinout": [{"pin": 1, "name": "IN", "type": "PWR"}],
                   "absolute_max": [{"param": "VIN", "value": "7"}],
                   "decoupling": [{"rail": "VIN", "value": "1uF"}],
                   "required_external": [{"description": "10uF output cap"}],
                   "design_checks": ["VIN within range"]},
        not_in_datasheet={
            "schematic.feedback_network": "fixed-output device",
            "schematic.enable_logic": "no enable pin on this package",
        },
    )
    result = validate_profile(profile)
    assert result.ok, result.errors
    assert result.declared_absent["schematic.feedback_network"]


def test_a_missing_expected_section_is_an_error_not_a_silence():
    profile = _profile(
        "power",
        schematic={"supply": [{"rail": "VIN"}],
                   "pinout": [{"pin": 1, "name": "IN"}]},
    )
    result = validate_profile(profile)
    assert not result.ok
    assert any("not_in_datasheet" in error for error in result.errors)


def test_a_required_section_cannot_be_declared_absent():
    """`not_in_datasheet` is for what a datasheet lacks, not for opting out."""
    profile = _profile("sensor", not_in_datasheet=["schematic.pinout"])
    result = validate_profile(profile)
    assert not result.ok
    assert any("cannot be declared" in error for error in result.errors)


def test_a_list_of_paths_is_accepted_when_there_is_nothing_to_add():
    profile = _profile("passive",
                       schematic={"passive": {"kind": "resistor", "value": "10k"},
                                  "absolute_max": [{"param": "P", "value": "0.1W"}]},
                       not_in_datasheet=["schematic.design_checks"])
    result = validate_profile(profile)
    assert result.ok, result.errors


def test_an_empty_section_is_missing_not_present():
    """An empty list looks like content to `is None` and like an answer to
    everything downstream."""
    profile = _profile("passive", schematic={"passive": {}, "absolute_max": [],
                                             "design_checks": []})
    result = validate_profile(profile)
    assert not result.ok
    assert any("empty" in error for error in result.errors)


def test_an_unknown_category_is_named_rather_than_defaulted():
    result = validate_profile(_profile("thingamajig"))
    assert not result.ok
    assert "thingamajig" in result.errors[0]


def test_an_alias_validates_and_says_how_it_was_read():
    profile = _profile("mux",
                       schematic={"supply": [{"rail": "VCC"}],
                                  "pinout": [{"pin": 1, "name": "SD"}],
                                  "absolute_max": [{"param": "VCC", "value": "6"}],
                                  "decoupling": [{"rail": "VCC", "value": "100nF"}],
                                  "design_checks": ["ADDR must not float"]},
                       software={"interface": {"protocol": "I2C"}})
    result = validate_profile(profile)
    assert result.ok, result.errors
    assert any("interface" in warning for warning in result.warnings)


def test_a_section_from_another_type_is_flagged():
    profile = _profile("passive",
                       schematic={"passive": {"kind": "resistor"},
                                  "absolute_max": [{"param": "P", "value": "0.1W"}],
                                  "design_checks": ["derate above 70C"],
                                  "feedback_network": {"pin": "FB"}})
    result = validate_profile(profile)
    assert result.ok, result.errors
    assert any("feedback_network" in warning for warning in result.warnings)


def test_a_missing_package_is_a_warning_not_a_failure():
    """ST7567 failed validation on this alone; a controller die sold bonded to
    a module has no package of its own."""
    profile = _profile("passive",
                       schematic={"passive": {"kind": "resistor"},
                                  "absolute_max": [{"param": "P", "value": "0.1W"}],
                                  "design_checks": ["derate above 70C"]})
    profile["component"].pop("package")
    result = validate_profile(profile)
    assert result.ok, result.errors
    assert any("package" in warning for warning in result.warnings)


# --- selection --------------------------------------------------------------

def test_a_connectors_mechanical_drawing_survives_the_budget():
    """Tier 3 is right for an IC and backwards for a connector: the drawing
    that gets dropped first is the datasheet's entire content."""
    chunks = _doc(("general", 1_000), ("typical characteristics", 40_000),
                  ("package information", 40_000))

    without = select_chunks(chunks, max_chars=60_000)
    assert "package information" not in {c.heading_hint for c in without.chunks}

    with_type = select_chunks(chunks, max_chars=60_000, category="connector")
    assert "package information" in {c.heading_hint for c in with_type.chunks}


def test_a_memory_parts_command_table_reaches_the_software_pass():
    """A flash part's driver contract is its opcode table, and the pass hints
    - written for register-mapped ICs - do not name it."""
    software = get_pass("software")
    assert "command set" not in software.hints
    assert "command set" in effective_hints(software, "memory")

    chunks = _doc(("general", 500), ("register page", 200_000),
                  ("command set", 50_000))
    selection = select_for_pass(chunks, software, max_chars=100_000,
                                category="memory")
    assert "command set" in {c.heading_hint for c in selection.chunks}


def test_a_part_type_does_not_change_selection_for_a_datasheet_that_fits():
    """Narrowing must cost the small datasheets nothing - they are sent whole
    to every pass either way."""
    chunks = _doc(("general", 1_000), ("pin description", 2_000),
                  ("package information", 1_000))
    for category in (None, "connector", "sensor"):
        selection = select_chunks(chunks, max_chars=100_000, category=category)
        assert len(selection.chunks) == 3, category


def test_an_unknown_category_selects_exactly_as_before():
    chunks = _doc(("general", 1_000), ("typical characteristics", 40_000),
                  ("package information", 40_000))
    assert (select_chunks(chunks, max_chars=60_000).chunks
            == select_chunks(chunks, max_chars=60_000, category="nonsense").chunks)


def test_promotion_only_applies_to_the_type_that_asked_for_it():
    assert heading_tier("package information") == 3
    assert heading_tier("package information", frozenset({"package information"})) == 1
    assert heading_tier("package information", frozenset({"contact ratings"})) == 3


# --- the prompt -------------------------------------------------------------

def test_a_discrete_is_not_shown_a_register_schema():
    """The point of narrowing: a MOSFET's prompt carried all twelve types'
    rules, including a register map it can never have."""
    text = schema_for("discrete", SCHEMA_DIR, CORE_PATH)
    assert "schematic.discrete" in text or "discrete:" in text
    assert "software.registers" not in text, "no register map for a MOSFET"
    assert "power_topology" not in text, "no converter fields either"


def test_a_known_type_is_shown_its_own_contract():
    text = schema_for("memory", SCHEMA_DIR, CORE_PATH)
    assert "memory_organization" in text
    assert "command_set" in text
    assert "Section contract for `memory`" in text


def test_no_category_shows_the_taxonomy_so_the_model_can_choose():
    text = schema_for(None, SCHEMA_DIR, CORE_PATH)
    assert "Choose exactly one" in text
    for name in PART_TYPE_NAMES:
        assert f"`{name}`" in text


def test_narrowing_is_smaller_than_showing_everything():
    everything = len(schema_for(None, SCHEMA_DIR, CORE_PATH))
    for name in PART_TYPE_NAMES:
        assert len(schema_for(name, SCHEMA_DIR, CORE_PATH)) < everything, name


def test_the_contract_tells_the_model_how_to_declare_an_absence():
    text = contract_markdown("power")
    assert "not_in_datasheet" in text
    assert "schematic.feedback_network" in text


def test_the_taxonomy_says_where_a_part_does_not_belong():
    """A bare enum makes a model pick the nearest word; naming the neighbour
    is what keeps MOSFETs out of `passive`."""
    table = taxonomy_markdown()
    assert "-> discrete" in table
    assert "-> electromechanical" in table


# --- pass skipping ----------------------------------------------------------

@pytest.mark.parametrize("category", ["mcu", "SoC", "fpga", "processor"])
def test_hal_covered_types_still_skip_the_register_pass(category):
    assert skip_registers_reason({"component": {"category": category}})


@pytest.mark.parametrize("category", ["sensor", "memory", "display", "interface"])
def test_peripheral_types_keep_their_register_pass(category):
    assert skip_registers_reason({"component": {"category": category}}) is None


# --- heading vocabulary added for the new types -----------------------------

@pytest.mark.parametrize(
    "heading, expected",
    [
        ("8. Instruction Set", "command set"),
        ("Command Table", "command set"),
        ("Truth Table", "truth table"),
        ("Function Table", "truth table"),
        ("Contact Ratings", "contact ratings"),
        ("Coil Data", "contact ratings"),
        ("Optical Characteristics", "optical characteristics"),
        ("Backlight", "optical characteristics"),
        ("Boot Configuration", "boot configuration"),
        ("Strapping Pins", "boot configuration"),
        ("Mechanical Specifications", "mechanical specifications"),
        ("Panel Cutout", "mechanical specifications"),
        # Unchanged: the wordings these rules sit next to.
        ("Serial Interface", "interface"),
        ("Mechanical Data", "package information"),
        ("Functional Description", "functional description"),
    ],
)
def test_new_headings_are_recognised(heading, expected):
    assert detect_heading_hint(f"# {heading}\n\nbody text\n") == expected
