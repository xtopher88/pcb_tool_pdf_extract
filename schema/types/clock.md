## `clock` — type-specific fields

### `schematic.clock` — frequency and load

```yaml
  clock:
    kind: enum               # crystal | resonator | xo | tcxo | vcxo | mems | buffer | pll
    frequency: string        # e.g. "32.768 kHz", "12 MHz"
    frequency_tolerance: string  # At 25 degC, e.g. "+/-10 ppm"
    frequency_stability: string  # Over temperature, e.g. "+/-20 ppm, -40 to 85 degC"
    aging: string            # e.g. "+/-3 ppm/year"
    load_capacitance: string # CL the crystal is specified for, e.g. "12.5 pF"
    esr_max: string          # Equivalent series resistance
    shunt_capacitance: string   # C0
    drive_level: string      # Maximum drive, e.g. "100 uW"
    mode: string             # e.g. "fundamental", "3rd overtone"
    output:                  # Active parts only (xo/tcxo/mems/buffer)
      type: enum             # CMOS | LVDS | LVPECL | clipped-sine
      duty_cycle: string
      rise_fall: string
      jitter: string         # RMS phase jitter, with its integration band
      output_enable: string  # OE/standby pin behaviour
    startup_time: string
    temperature_range: string
```

### Load capacitors

For a crystal, `schematic.required_external` must carry the two load
capacitors and how they follow from CL — `C = 2*(CL - Cstray)`, with the stray
capacitance the datasheet or the MCU assumes. This is the single most common
crystal design error and the reason the type exists separately from `passive`:
a crystal specified for 12.5 pF with 22 pF capacitors runs off frequency.

An active oscillator has a supply rail and needs decoupling; a bare crystal has
neither. Declare the ones that do not apply under `not_in_datasheet`.
