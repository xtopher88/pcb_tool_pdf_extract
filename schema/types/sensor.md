## `sensor` — type-specific fields

A sensor's profile has to answer two questions a driver cannot guess: what the
output words mean, and what has to be true before they mean anything.

### `software.data_output` — output data format

```yaml
  data_output:
    axes: [string]           # e.g. ["X", "Y", "Z"], ["temperature"], ["CH0".."CH5"]
    format: string           # e.g. "16-bit signed two's complement, MSB first"
    registers: [string]      # Registers holding output data, in read order
    lsb_per_unit: float      # Sensitivity, LSB per physical unit
    unit: string             # Physical unit, e.g. "uT", "mdps", "mg", "degC", "V"
    full_scale: string       # e.g. "+/-2 g" or "0 to VREF"; omit if config-dependent
    scale_note: string       # When sensitivity depends on configuration, say so here
    conversion: string       # Formula from raw code to physical value, if given
```

`lsb_per_unit` is config-dependent on most parts. Omit it and write
`scale_note` rather than picking one range's value as if it were the only one.

### Converters (ADC/DAC)

Record the reference and the analog input arrangement where the datasheet
gives them, in `schematic.design_checks` and `schematic.required_external`:
reference source and its decoupling, input range relative to the supply, input
impedance or sampling capacitance, and any anti-alias filtering the datasheet
requires. These are the checks a schematic review actually runs on a converter.
