# Component Profile Schema — core

**Version:** 2.0
**Purpose:** Standardised format for extracting datasheet information for
schematic validation and firmware code generation.

Each component profile is a YAML file. This document defines the blocks that
every part type shares. The blocks that differ by part type live in
`schema/types/<type>.md`, and only the relevant one is shown to the model.

The taxonomy itself — the twelve part types, what belongs in each, and which
sections each requires — is defined in `src/pcb_tool_pdf_extract/part_types.py`
and printed by `pcb_tool_pdf_extract part-types`. It is code rather than prose
because chunk selection, prompt assembly and validation all read it, and three
copies of a taxonomy is three taxonomies.

---

## Section contract

Every part type declares each section as one of three levels:

| Level | Meaning |
|---|---|
| **required** | The profile is invalid without it. |
| **expected** | Fill it in, **or** list the path under `not_in_datasheet` with a reason. |
| **optional** | Include it when the datasheet supports it. |

### `not_in_datasheet` — absent on purpose

An absent section has two very different meanings: the datasheet never had it,
or extraction lost it. They must not look alike.

```yaml
not_in_datasheet:
  schematic.feedback_network: "fixed-output device; output voltage set internally"
  schematic.supply: "passive switch; no supply rail"
```

A list is accepted too, when there is nothing useful to say:

```yaml
not_in_datasheet: [schematic.decoupling]
```

Declaring a section here satisfies an *expected* section. It does not satisfy
a required one — a part type's required sections are the ones that part cannot
meaningfully lack.

---

## `component` — identity (all types)

```yaml
component:
  part_number: string        # Exact manufacturer part number, e.g. "BMM350"
  manufacturer: string       # Manufacturer name, e.g. "Bosch Sensortec"
  description: string        # One-line functional description
  category: enum             # One of the twelve part types
  subtype: string            # What the part actually is, in free text:
                             # "SPI NOR flash", "N-channel MOSFET", "rotary encoder"
  package: string            # Package type, e.g. "LGA-14", "SOT-23-5", "TQFP-100"
  variants: [string]         # Other orderable parts this datasheet covers
  datasheet_file: string     # Source filename
  datasheet_version: string  # Document version/revision from the cover
  profile_date: date         # ISO 8601
  profile_completeness:      # Namespaces populated
    - schematic
    - software
```

`category` decides which contract the profile is held to, so it is the one
field worth arguing about. `subtype` carries the precision the enum cannot: a
category is a schema selector, not a description.

---

## `schematic` — electrical and PCB validation

### `schematic.supply` — power rails

```yaml
schematic:
  supply:
    - rail: string           # Rail name as labelled in the datasheet, e.g. "VDD"
      pin: string            # Pin name(s), e.g. "VDD" or "VDD,VDD2"
      min: float             # Minimum voltage (V)
      typ: float             # Typical voltage (V); omit if not specified
      max: float             # Maximum voltage (V)
      unit: V                # Always "V"
      note: string           # e.g. "Must power up before VDDIO"
```

List every rail separately. Sequencing constraints between rails go in `note`.

### `schematic.current` — supply current

```yaml
  current:
    - mode: string           # e.g. "active", "standby", "shutdown"
      typ: float
      max: float
      unit: enum             # "mA" | "uA" | "nA"
      condition: string      # e.g. "400kHz I2C, ODR=100Hz"
```

### `schematic.absolute_max` — absolute maximum ratings

```yaml
  absolute_max:
    - param: string          # e.g. "VDD", "IO voltage", "ESD (HBM)"
      value: string          # String, so ranges survive: "-0.3 to 4.8"
      unit: string           # Omit when already in value
```

### `schematic.pinout` — pin descriptions

```yaml
  pinout:
    - pin: int|string        # Pin number, or designation for BGA/LGA ("A1")
      name: string           # Pin name as in the datasheet
      type: enum             # PWR | GND | IN | OUT | BIDIR | OD | ANALOG | CLK | NC
      description: string    # Function; include configuration options if any
```

| Pin type | Meaning |
|---|---|
| `PWR` | Power supply input |
| `GND` | Ground |
| `IN` | Digital input |
| `OUT` | Digital output (push-pull) |
| `BIDIR` | Bidirectional digital (e.g. I2C SDA) |
| `OD` | Open-drain output |
| `ANALOG` | Analog signal pin |
| `CLK` | Clock input or output |
| `NC` | No connect |

One entry per physical pin. Where a datasheet documents several package
variants, extract the package named in `component.package` and say in
`description` when a pin exists only in one variant — merging two variants into
one list produces a pin count that matches no real part.

### `schematic.decoupling` — bypass capacitors

```yaml
  decoupling:
    - rail: string           # Supply rail this applies to
      value: string          # e.g. "100nF", "10uF"
      type: string           # "ceramic" | "electrolytic" | "tantalum"
      voltage_rating: string # Omit if obvious
      count: int             # When the datasheet asks for one per pin
      placement: string      # e.g. "Within 0.5mm of the VDD pin"
```

### `schematic.required_external` — mandatory external components

```yaml
  required_external:
    - description: string    # e.g. "10k pull-up on the EN pin"
      reason: string         # Why it is required
```

### `schematic.thermal` — thermal limits

```yaml
  thermal:
    tj_max: string           # Maximum junction temperature
    operating_range: string  # Ambient operating range
    storage_range: string
    rtheta_ja: string        # Junction-to-ambient, with the board it assumes
    rtheta_jc: string
    power_dissipation: string
    note: string             # e.g. "Derate above 25 degC; assumes 1 sq in of 1oz copper"
```

### `schematic.design_checks` — rules to verify on a schematic

```yaml
  design_checks:
    - string                 # A condition to verify, written so it can be checked
                             # e.g. "ADDR must not float - tie high or low explicitly"
                             # e.g. "INT requires an external pull-up if used"
```

This is the section a schematic review actually runs. Write each check as
something that is either true or false of a schematic, not as advice.

---

## Naming conventions

- Hex values: lowercase with an `0x` prefix — `0x14`, `0xff`
- Register names: exactly as the datasheet writes them
- Pin names: exactly as the datasheet writes them, case-sensitive
- Voltages: volts as a float, never `"3V3"`
- Frequencies: numeric with an explicit `unit`
- Dates: ISO 8601, `YYYY-MM-DD`
- Units in ASCII where the datasheet's symbol is not: `uF`, `degC`, `+/-`,
  `ohm` — a profile is read by tools with mixed encoding support

---

## Extraction rules

- Only facts supported by the provided datasheet text. Omit rather than guess.
- Keep the datasheet's own conditions attached to a value: `rds_on` without its
  VGS, or `max_clock` without its supply voltage, reads as a fact and is not one.
- Where a datasheet covers a family, extract the part named in
  `component.part_number` and list the others under `component.variants`.
- An expected section you cannot find goes under `not_in_datasheet` with a
  reason. Silence is the one thing that cannot be reviewed.

---

## Changelog

| Version | Date | Notes |
|---|---|---|
| 1.0 | 2026-03-23 | Initial schema; six categories, one document |
| 2.0 | 2026-09-08 | Twelve part types; core split from per-type fragments; `not_in_datasheet`; `subtype`, `variants`, `schematic.thermal` |
