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

### Supplies and decoupling

`schematic.supply` must list **every** rail separately — VDD, VDDA, VDDIO,
VBAT, VREF+, core rails and their regulator pins — with the sequencing
constraints between them in `note`. `schematic.decoupling` should give the
per-pin capacitor count the datasheet asks for, not one entry for the part.

### Programming and debug

Record the debug interface under `software.interface` (`SWD`, `JTAG`) and the
pins under `schematic.design_checks` when the datasheet imposes conditions,
e.g. a debug pin that must not be pulled low at reset.
