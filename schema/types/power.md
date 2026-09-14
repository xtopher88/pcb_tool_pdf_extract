## `power` — type-specific fields

### `schematic.feedback_network` — adjustable-output parts

```yaml
  feedback_network:
    pin: string              # Feedback pin name
    vref: float              # Internal reference voltage (V)
    vref_tolerance: string   # e.g. "+/-1%"
    formula: string          # e.g. "Vout = Vref * (1 + R1/R2)"
    r_range: string          # Recommended divider impedance, e.g. "10k-100k"
    feedforward_cap: string  # When the datasheet requires one, e.g. "22pF across R1"
    example:
      vout: float
      r1: string             # Top resistor, e.g. "100k"
      r2: string             # Bottom resistor
```

A fixed-output part has no feedback network. Say so under `not_in_datasheet`
(`schematic.feedback_network: fixed-output device, output set internally`)
rather than omitting the section silently — a reviewer cannot otherwise tell
that from an extraction that missed it.

### `schematic.enable_logic` — enable/shutdown pin

```yaml
  enable_logic:
    pin: string
    active: enum             # "high" | "low"
    threshold_high: float    # Logic high threshold (V)
    threshold_low: float     # Logic low threshold (V)
    max_voltage: float       # Highest voltage the pin tolerates (V)
    internal_pullup: bool    # true if the pin has an internal pull-up
    float_behaviour: string  # What happens if the pin is left open
    note: string             # e.g. "Do not tie above VIN"
```

### `schematic.power_topology` — switching converters

```yaml
  power_topology:
    topology: enum           # buck | boost | buck-boost | inverting | LDO |
                             # charge-pump | charger | load-switch | reference
    switching_frequency:
      value: float
      unit: enum             # kHz | MHz
      note: string           # Fixed, adjustable via RT, or spread-spectrum
    inductor:
      value: string          # e.g. "4.7uH"
      saturation_current: string
      formula: string        # Selection formula, if the datasheet gives one
    input_capacitance: string
    output_capacitance: string
    esr_requirement: string  # When stability depends on it
    soft_start: string       # Time, or the capacitor that sets it
    current_limit: string
    dropout: string          # LDO: dropout voltage at rated current
    psrr: string             # LDO: PSRR at a stated frequency
```

Omit the fields a topology does not have — an LDO has no inductor, a buck has
no dropout figure.

### Required external components

`schematic.required_external` carries what the part cannot work without:
bootstrap capacitor, catch diode, sense resistor, minimum load, compensation
network. Give the value and the reason, not just the component.
