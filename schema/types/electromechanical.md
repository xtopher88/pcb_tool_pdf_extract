## `electromechanical` — type-specific fields

Switches, encoders, relays (mechanical and solid state), buzzers, motors and
fans. The electrical behaviour is set by something moving, or by an isolated
control input switching a load, so the profile has two sides: what drives it
and what it switches.

### `schematic.contacts` — switching side

```yaml
  contacts:
    arrangement: string      # e.g. "SPDT", "DPDT", "1 Form A (SPST-NO)", "quadrature A/B + push"
    poles: int
    throws: int
    type: enum               # momentary | maintained | detented | relay | ssr | encoder
    ratings:
      switched_voltage: string    # e.g. "250 VAC", "30 VDC"
      switched_current: string    # e.g. "5 A resistive"
      load_type: string           # Resistive, inductive, lamp — and the derating for each
      contact_resistance: string
      dielectric_strength: string
      insulation_resistance: string
      life_electrical: string     # Operations at rated load
      life_mechanical: string
      bounce_time: string         # Contact bounce, e.g. "5 ms max"
    output:                  # Solid state relay / SSR only
      device: string         # e.g. "SCR", "triac", "MOSFET"
      zero_cross: bool
      off_state_leakage: string
      on_state_drop: string
      dv_dt: string
      i2t: string            # Surge rating, for fusing
    actuation:
      kind: string           # e.g. "toggle lever", "tactile plunger", "12mm shaft"
      operating_force: string
      travel: string
      detents: int           # Encoder/rotary parts
      pulses_per_revolution: int
      phase_relationship: string  # e.g. "A leads B clockwise, 30 detents / 15 pulses"
```

### Control side

For a relay or SSR, `schematic.supply` describes the coil or control input:
`rail: COIL` (or `CONTROL`), pick-up and drop-out voltage, coil resistance or
control current, and the isolation voltage between input and output in `note`.
For a passive switch or encoder there is no supply — declare
`schematic.supply` under `not_in_datasheet` with the reason.

### What the board must add

`schematic.required_external` is required for this type because these parts
almost always need something: a flyback diode across a relay coil, a
transistor or driver able to sink the coil current, RC debounce or firmware
debounce for a switch (give the bounce time), pull-ups on encoder outputs, a
snubber across an inductive load. Say what and why.
