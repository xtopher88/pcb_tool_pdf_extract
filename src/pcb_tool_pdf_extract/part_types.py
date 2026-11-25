"""The part taxonomy: what kinds of part exist, and what each one's profile owes.

A component profile is only as good as the contract it is held to, and one
contract cannot fit every part. A buck regulator has a feedback network and no
register map; a USB-C receptacle has neither, and no supply rail either. The
six categories this project started with (`sensor`, `power`, `mcu`, `mux`,
`interface`, `passive`) had `passive` absorbing everything that was not an IC -
a toggle switch, a connector drawing and a MOSFET were all filed there - and
then required each of them to declare a supply rail. Three of seven validation
failures came from that alone: the rules were reporting a schema defect as a
data defect.

Each part type here carries four things, and each is used somewhere concrete:

- **`summary` / `includes` / `not_this`** - how to tell this type from its
  neighbours. These become the taxonomy table in the prompt, so the model
  chooses a category against written rules rather than a bare enum.
- **`required` / `expected` / `optional`** - the section contract, used by
  validation. Three levels rather than two, because "absent" has two meanings:
  an expected section may be filled *or* declared under `not_in_datasheet`,
  which is how a part that genuinely has no supply rail differs from an
  extraction that lost one.
- **`extra_schematic` / `extra_software`** - datasheet sections this type is
  built from that the default pass hints do not name. A connector's substance
  is in its mechanical drawing, which is tier 3 and therefore the first thing
  dropped from an over-budget prompt. Knowing the part type lets selection
  keep it.
- **`fragments`** - the schema blocks this type needs, shown to the model
  instead of every other type's (`schema/types/<fragment>.md`). Six of the
  twelve types have no firmware contract at all, so they never see the
  software blocks: a MOSFET's prompt does not carry a register-map schema.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


#: Sections every profile has, whatever the part is.
UNIVERSAL_REQUIRED = ("component",)


@dataclass(frozen=True)
class PartType:
    """One part type and the profile contract that fits it."""

    name: str
    summary: str
    includes: tuple[str, ...]
    not_this: tuple[str, ...]
    required: tuple[str, ...]
    expected: tuple[str, ...]
    optional: tuple[str, ...]
    fragments: tuple[str, ...]
    extra_schematic: frozenset[str] = frozenset()
    extra_software: frozenset[str] = frozenset()

    @property
    def promoted_headings(self) -> frozenset[str]:
        """Heading names worth keeping for this type when the budget bites."""
        return self.extra_schematic | self.extra_software


PART_TYPES: tuple[PartType, ...] = (
    PartType(
        name="sensor",
        summary="senses or converts a physical quantity and reports it over a "
                "digital interface",
        includes=("IMU", "magnetometer", "temperature/humidity sensor",
                  "delta-sigma or SAR ADC", "DAC", "current-sense amplifier",
                  "touch controller", "time-of-flight ranger"),
        not_this=("a memory device -> memory",
                  "a general-purpose analog switch or mux -> interface"),
        required=(*UNIVERSAL_REQUIRED, "schematic.supply", "schematic.pinout",
                  "software.interface"),
        expected=("schematic.absolute_max", "schematic.decoupling",
                  "schematic.design_checks", "software.registers",
                  "software.init_sequence", "software.data_output"),
        optional=("schematic.current", "schematic.required_external",
                  "schematic.thermal", "software.addressing",
                  "software.interrupt", "software.driver_notes"),
        fragments=("_software", "sensor"),
    ),
    PartType(
        name="power",
        summary="converts, regulates or gates a supply rail",
        includes=("LDO", "buck/boost/buck-boost converter", "battery charger",
                  "load switch", "voltage reference", "supervisor/reset IC",
                  "power MUX", "gate driver"),
        not_this=("a bare MOSFET or diode -> discrete",
                  "a relay, mechanical or solid state -> electromechanical"),
        required=(*UNIVERSAL_REQUIRED, "schematic.supply", "schematic.pinout"),
        expected=("schematic.absolute_max", "schematic.decoupling",
                  "schematic.required_external", "schematic.design_checks",
                  "schematic.enable_logic", "schematic.feedback_network"),
        optional=("schematic.current", "schematic.thermal",
                  "schematic.power_topology", "software.interface",
                  "software.registers", "software.addressing"),
        fragments=("_software", "power"),
        extra_schematic=frozenset({"application information",
                                   "thermal information",
                                   "power supply recommendations",
                                   "layout guidelines"}),
    ),
    PartType(
        name="mcu",
        summary="runs firmware: microcontroller, microprocessor, SoC or FPGA",
        includes=("MCU", "MPU", "application SoC", "FPGA/CPLD",
                  "wireless SoC or module with an on-board core"),
        not_this=("a fixed-function peripheral with a register map -> sensor "
                  "or interface",
                  "an external flash the part boots from -> memory"),
        required=(*UNIVERSAL_REQUIRED, "schematic.supply", "schematic.pinout"),
        expected=("schematic.absolute_max", "schematic.decoupling",
                  "schematic.required_external", "schematic.design_checks",
                  "schematic.clock_sources", "schematic.boot_config"),
        optional=("schematic.current", "schematic.thermal",
                  "schematic.pin_functions",
                  "software.interface", "software.driver_notes",
                  "software.registers"),
        fragments=("_software", "mcu"),
        # `boot configuration` because `schematic.boot_config` is expected: a
        # pass that can never see the section cannot fill it (RP2350 DS-4 lost
        # all 20K characters of it to the budget before this was added).
        extra_schematic=frozenset({"power supply recommendations",
                                   "application information",
                                   "boot configuration"}),
    ),
    PartType(
        name="memory",
        summary="stores data, addressed by command rather than by register",
        includes=("SPI/QSPI NOR flash", "NAND flash", "I2C/SPI EEPROM",
                  "FRAM/MRAM", "SRAM", "SD/eMMC"),
        not_this=("an MCU with internal flash -> mcu",
                  "a display controller with a frame buffer -> display"),
        required=(*UNIVERSAL_REQUIRED, "schematic.supply", "schematic.pinout",
                  "software.interface", "software.memory_organization"),
        expected=("schematic.absolute_max", "schematic.decoupling",
                  "schematic.design_checks", "software.command_set",
                  "software.init_sequence"),
        optional=("schematic.current", "schematic.required_external",
                  "software.registers", "software.addressing",
                  "software.driver_notes"),
        fragments=("_software", "_command_set", "memory"),
        extra_schematic=frozenset({"timing characteristics"}),
        extra_software=frozenset({"command set", "interface",
                                  "timing characteristics"}),
    ),
    PartType(
        name="interface",
        summary="moves signals between buses, voltage domains or connectors "
                "without interpreting the payload",
        includes=("USB/UART bridge", "CAN/RS-485/LVDS transceiver",
                  "level shifter", "I2C or analog mux/switch", "IO expander",
                  "USB hub", "PHY", "digital isolator"),
        not_this=("a part that converts a physical quantity -> sensor",
                  "a part whose output is a panel -> display"),
        required=(*UNIVERSAL_REQUIRED, "schematic.supply", "schematic.pinout"),
        expected=("schematic.absolute_max", "schematic.decoupling",
                  "schematic.design_checks", "software.interface"),
        optional=("schematic.current", "schematic.required_external",
                  "schematic.signal_paths", "software.addressing",
                  "software.registers", "software.init_sequence",
                  "software.interrupt", "software.driver_notes"),
        fragments=("_software", "interface"),
        extra_schematic=frozenset({"timing characteristics"}),
        extra_software=frozenset({"interface", "timing characteristics"}),
    ),
    PartType(
        name="display",
        summary="drives a display panel, or is a module with one attached",
        includes=("LCD/OLED controller-driver", "COG display module",
                  "segment or LED matrix driver", "e-paper controller"),
        not_this=("a bare LED -> discrete",
                  "a backlight boost converter on its own -> power"),
        required=(*UNIVERSAL_REQUIRED, "schematic.supply", "schematic.pinout",
                  "schematic.display"),
        expected=("schematic.absolute_max", "schematic.required_external",
                  "schematic.decoupling", "schematic.design_checks",
                  "software.interface", "software.command_set",
                  "software.init_sequence"),
        optional=("schematic.current", "software.registers",
                  "software.driver_notes"),
        fragments=("_software", "_command_set", "display"),
        extra_schematic=frozenset({"optical characteristics",
                                   "application information"}),
        extra_software=frozenset({"command set", "interface",
                                  "timing characteristics"}),
    ),
    PartType(
        name="logic",
        summary="implements a fixed digital function with no programmable state",
        includes=("74-series gate/buffer/inverter", "shift register",
                  "flip-flop or latch", "decoder/encoder", "comparator",
                  "monostable"),
        not_this=("a bus switch or level translator -> interface",
                  "anything with a register map -> interface or sensor"),
        required=(*UNIVERSAL_REQUIRED, "schematic.supply", "schematic.pinout",
                  "schematic.logic"),
        expected=("schematic.absolute_max", "schematic.decoupling",
                  "schematic.design_checks"),
        optional=("schematic.current", "schematic.required_external",
                  "schematic.thermal"),
        fragments=("logic",),
        extra_schematic=frozenset({"truth table", "timing characteristics"}),
    ),
    PartType(
        name="discrete",
        summary="a single-function semiconductor: one junction or one channel",
        includes=("MOSFET", "BJT", "diode", "Schottky", "TVS/ESD diode",
                  "Zener", "LED", "optocoupler", "thyristor/triac"),
        not_this=("a gate driver or regulator built around one -> power",
                  "a resistor, capacitor, inductor or ferrite -> passive"),
        required=(*UNIVERSAL_REQUIRED, "schematic.pinout", "schematic.discrete"),
        expected=("schematic.absolute_max", "schematic.thermal",
                  "schematic.design_checks"),
        optional=("schematic.required_external", "schematic.supply"),
        fragments=("discrete",),
        extra_schematic=frozenset({"thermal information",
                                   "typical characteristics"}),
    ),
    PartType(
        name="connector",
        summary="a mating interface: contacts, a shell, and no active silicon",
        includes=("USB receptacle", "pin header/socket", "FFC/FPC connector",
                  "barrel jack", "terminal block", "card socket",
                  "board-to-board connector"),
        not_this=("the datasheet of the part that plugs in -> that part's type",
                  "a cable assembly with electronics in it -> interface"),
        required=(*UNIVERSAL_REQUIRED, "schematic.pinout", "schematic.connector"),
        expected=("schematic.absolute_max", "schematic.design_checks"),
        optional=("schematic.required_external",),
        fragments=("connector",),
        extra_schematic=frozenset({"package information",
                                   "mechanical specifications"}),
    ),
    PartType(
        name="electromechanical",
        summary="a part whose electrical behaviour is set by something moving, "
                "or by an isolated control input switching a load",
        includes=("toggle/tactile/slide switch", "rotary encoder",
                  "electromechanical relay", "solid state relay", "buzzer",
                  "motor", "fan", "thermal cut-off"),
        not_this=("a load switch IC -> power",
                  "a piezo element with no drive circuit -> passive"),
        required=(*UNIVERSAL_REQUIRED, "schematic.pinout", "schematic.contacts"),
        expected=("schematic.absolute_max", "schematic.required_external",
                  "schematic.design_checks"),
        optional=("schematic.supply", "schematic.current",
                  "schematic.thermal"),
        fragments=("electromechanical",),
        extra_schematic=frozenset({"contact ratings", "package information",
                                   "mechanical specifications"}),
    ),
    PartType(
        name="clock",
        summary="produces or conditions a clock",
        includes=("quartz crystal", "ceramic resonator", "XO/TCXO/VCXO",
                  "MEMS oscillator", "clock buffer or PLL"),
        not_this=("an MCU's internal oscillator -> mcu",
                  "an RC timing network -> passive"),
        required=(*UNIVERSAL_REQUIRED, "schematic.pinout", "schematic.clock"),
        expected=("schematic.absolute_max", "schematic.required_external",
                  "schematic.design_checks"),
        optional=("schematic.supply", "schematic.current",
                  "schematic.decoupling"),
        fragments=("clock",),
        extra_schematic=frozenset({"application information",
                                   "package information"}),
    ),
    PartType(
        name="passive",
        summary="a two- or three-terminal component with no semiconductor "
                "junction",
        includes=("resistor", "capacitor", "inductor", "ferrite bead",
                  "fuse/PTC", "varistor", "resistor or filter network",
                  "common-mode choke"),
        not_this=("a crystal or resonator -> clock",
                  "a TVS or ESD diode -> discrete",
                  "a switch, encoder or relay -> electromechanical"),
        required=(*UNIVERSAL_REQUIRED, "schematic.passive"),
        expected=("schematic.absolute_max", "schematic.design_checks"),
        optional=("schematic.pinout", "schematic.thermal",
                  "schematic.required_external"),
        fragments=("passive",),
        extra_schematic=frozenset({"package information"}),
    ),
)

BY_NAME: dict[str, PartType] = {part_type.name: part_type for part_type in PART_TYPES}
PART_TYPE_NAMES: tuple[str, ...] = tuple(BY_NAME)

#: Older or narrower names that mean one of the types above.
#:
#: `mux` was its own category and is now a kind of `interface` - its contract
#: was already almost identical, and one fewer near-duplicate is one fewer
#: coin-flip for whatever chooses the category. The rest are wordings a model
#: reasonably reaches for; mapping them is cheaper than failing a profile over
#: a synonym.
ALIASES: dict[str, str] = {
    "mux": "interface",
    "switch": "interface",
    "transceiver": "interface",
    "bridge": "interface",
    "processor": "mcu",
    "soc": "mcu",
    "mpu": "mcu",
    "fpga": "mcu",
    "microcontroller": "mcu",
    "flash": "memory",
    "eeprom": "memory",
    "sram": "memory",
    "adc": "sensor",
    "dac": "sensor",
    "analog": "sensor",
    "regulator": "power",
    "pmic": "power",
    "ldo": "power",
    "mosfet": "discrete",
    "transistor": "discrete",
    "diode": "discrete",
    "led": "discrete",
    "optocoupler": "discrete",
    "relay": "electromechanical",
    "encoder": "electromechanical",
    "electro-mechanical": "electromechanical",
    "electro_mechanical": "electromechanical",
    "crystal": "clock",
    "oscillator": "clock",
    "resonator": "clock",
    "lcd": "display",
    "oled": "display",
}

#: Part types whose register map a vendor HAL already covers, so extracting it
#: costs a great deal and serves nobody. Used by
#: `extract_profile.skip_registers_reason`.
HAL_COVERED_TYPES = frozenset({"mcu"})


def normalize_category(value: object) -> str | None:
    """The canonical part type for whatever the model wrote, or None.

    Case, spacing and the synonyms in ALIASES are not disagreements worth
    failing over. Anything else returns None, which the caller reports -
    silently substituting a default here would hide exactly the case where
    the taxonomy is missing a type.
    """
    if not isinstance(value, str):
        return None
    key = value.strip().lower().replace(" ", "_")
    if key in BY_NAME:
        return key
    return ALIASES.get(key)


def get_part_type(category: object) -> PartType | None:
    """The PartType for a category name (or alias), or None if unknown."""
    name = normalize_category(category)
    return BY_NAME.get(name) if name else None


def section_needs(
    category: object,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """(required, expected, optional) section paths for a category."""
    part_type = get_part_type(category)
    if part_type is None:
        return UNIVERSAL_REQUIRED, (), ()
    return part_type.required, part_type.expected, part_type.optional


def promoted_headings(category: object) -> frozenset[str]:
    """Heading names this part type is built from beyond the usual tier 1."""
    part_type = get_part_type(category)
    return part_type.promoted_headings if part_type else frozenset()


def extra_hints_for_pass(category: object, pass_name: str) -> frozenset[str]:
    """Sections a pass must also select for this part type.

    Split by pass because the two halves want different pages: a memory part's
    command set belongs to the software pass, its timing tables to both, and a
    connector's mechanical drawing only to the schematic pass.
    """
    part_type = get_part_type(category)
    if part_type is None:
        return frozenset()
    if pass_name == "schematic":
        return part_type.extra_schematic
    return part_type.extra_software


# --- prompt material --------------------------------------------------------

def taxonomy_markdown() -> str:
    """The taxonomy as the model sees it: rule, examples, and where not to file.

    `not_this` is the half that does the work. A bare enum makes a model pick
    the nearest word; naming the neighbour a part belongs to instead is what
    keeps MOSFETs out of `passive`.
    """
    lines = ["| Category | What it is | Typical parts | Not this |",
             "|---|---|---|---|"]
    for part_type in PART_TYPES:
        includes = "; ".join(part_type.includes)
        not_this = "; ".join(part_type.not_this) or "-"
        lines.append(
            f"| `{part_type.name}` | {part_type.summary} | {includes} | {not_this} |"
        )
    return "\n".join(lines)


def contract_markdown(category: object) -> str:
    """The section contract for one category, written as instructions.

    Required, expected and optional are spelled out rather than tabulated
    because this goes into a prompt: the model has to know that an expected
    section it cannot find must be declared under `not_in_datasheet`, not left
    silently absent.
    """
    part_type = get_part_type(category)
    if part_type is None:
        return ""
    def joined(paths: tuple[str, ...]) -> str:
        return ", ".join(f"`{path}`" for path in paths) or "(none)"

    return "\n".join([
        f"## Section contract for `{part_type.name}`",
        "",
        f"This part is a {part_type.name}: {part_type.summary}.",
        "",
        f"- **Required** - the profile is invalid without these: "
        f"{joined(part_type.required)}.",
        f"- **Expected** - fill these in, or list the path under "
        f"`not_in_datasheet` with a one-line reason: {joined(part_type.expected)}.",
        f"- **Optional** - include when the datasheet supports them: "
        f"{joined(part_type.optional)}.",
        "",
        "Do not emit sections belonging to other part types.",
    ])


def fragment_paths(category: object, schema_dir: Path) -> list[Path]:
    """Schema fragment files for a category, in the order they should be shown."""
    part_type = get_part_type(category)
    if part_type is None:
        return []
    paths = [schema_dir / "types" / f"{name}.md" for name in part_type.fragments]
    return [path for path in paths if path.is_file()]


def schema_for(category: object, schema_dir: Path, core_path: Path) -> str:
    """The schema text for one prompt: core, then this type's block and contract.

    With a known category this is the whole point of the taxonomy - the model
    sees its own type's fields and nothing else, instead of all twelve. With no
    category it sees the core plus the taxonomy table and is asked to choose;
    every type block is appended so it can fill whichever one it picks.
    """
    core = core_path.read_text(encoding="utf-8")
    part_type = get_part_type(category)

    if part_type is None:
        blocks = [core, "## Part categories\n\nChoose exactly one for "
                        "`component.category`:\n\n" + taxonomy_markdown()]
        seen: set[Path] = set()
        for candidate in PART_TYPES:
            for name in candidate.fragments:
                path = schema_dir / "types" / f"{name}.md"
                if path.is_file() and path not in seen:
                    seen.add(path)
                    blocks.append(path.read_text(encoding="utf-8"))
        return "\n\n---\n\n".join(blocks)

    blocks = [core]
    blocks.extend(path.read_text(encoding="utf-8")
                  for path in fragment_paths(category, schema_dir))
    blocks.append(contract_markdown(category))
    return "\n\n---\n\n".join(block for block in blocks if block.strip())
