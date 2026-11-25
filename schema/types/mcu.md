## `mcu` — type-specific fields

Firmware for these parts is written against the vendor's HAL, not against the
register map, so **do not extract the register map**. What a schematic review
needs instead is the part's power, clock, boot and debug wiring.

### `schematic.clock_sources` — oscillators and their external parts

```yaml
  clock_sources:
    - name: string           # e.g. "HSE", "LSE", "XIN/XOUT", "internal RC"
      type: enum             # crystal | resonator | external-clock | internal-rc | pll
      frequency: string      # e.g. "4-48 MHz", "32.768 kHz", "12 MHz"
      pins: [string]         # e.g. ["OSC_IN", "OSC_OUT"]
      load_capacitance: string  # Recommended CL, when the datasheet gives one
      required: bool         # true when the part cannot run without it
      note: string           # e.g. "USB requires an external crystal"
```

### `schematic.boot_config` — reset and boot strapping

```yaml
  boot_config:
    reset_pin: string        # e.g. "NRST"
    reset_active: enum       # "high" | "low"
    reset_internal_pullup: bool
    reset_capacitor: string  # When the datasheet recommends one
    modes:                   # Boot mode selection table
      - pins: string         # e.g. "BOOT0=0"
        mode: string         # e.g. "boot from main flash"
    strapping_pins: [string] # Pins sampled at reset whose level matters
    note: string             # e.g. "BOOT0 is sampled only at rising edge of NRST"
```

`strapping_pins` is the field a schematic review depends on: a pin sampled at
reset and reused afterwards is where dual-purpose wiring goes wrong.

### `schematic.pin_functions` — what each pin can do, per package

**Do not fill this section.** It is built from the datasheet's pinout and
function-select tables by a table parser and merged into the profile after
extraction, because a 48 x 12 table is exactly what gets retyped with quiet
mistakes. Leave it out of your output; it is described here so the merged
profile has one documented shape.

```yaml
  pin_functions:             # one entry per package the datasheet covers
    - package: string        # e.g. "QFN-80"; matches component.package or a variant's
      parts: [string]        # part numbers sold in this package, e.g. ["RP2350B", "RP2354B"]
      source: string         # document + revision, section, table names, pages
      method: enum           # parsed | model | manual - how this table was produced
      selectors: [string]    # function-select column names, in datasheet order, e.g. ["F0", ..., "F11"]
      pins:                  # every package pin exactly once, power pins included
        - pin: int|string    # package pin number, as the KiCad symbol numbers it
          name: string       # pin name in the datasheet, e.g. "GPIO40", "IOVDD"
          gpio: int          # GPIO index, when the pin is a GPIO
          functions:         # selector -> function, only selectors with a function
            F1: string       #   e.g. "SPI1 RX"
          analog: string     # analog function, e.g. "ADC0"
          notes: [string]    # per-pin limits: 5 V tolerance, strapping, errata, reset state
      notes: [string]        # package-level facts, e.g. which GPIOs exist only here
```

### Supplies and decoupling

`schematic.supply` must list **every** rail separately — VDD, VDDA, VDDIO,
VBAT, VREF+, core rails and their regulator pins — with the sequencing
constraints between them in `note`. `schematic.decoupling` should give the
per-pin capacitor count the datasheet asks for, not one entry for the part.

### Programming and debug

Record the debug interface under `software.interface` (`SWD`, `JTAG`) and the
pins under `schematic.design_checks` when the datasheet imposes conditions,
e.g. a debug pin that must not be pulled low at reset.
