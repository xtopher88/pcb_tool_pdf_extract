## `interface` — type-specific fields

An interface part is defined by what crosses it: which signals, in which
direction, between which voltage domains.

### `schematic.signal_paths` — channels and domains

```yaml
  signal_paths:
    - name: string           # Channel or port name, e.g. "A1/B1", "CANH/CANL", "SD0"
      pins: [string]         # Pins that make up this path
      direction: enum        # "A->B" | "B->A" | "bidirectional" | "auto"
      domain_a: string       # Supply rail that sets the level on side A, e.g. "VCCA"
      domain_b: string       # Supply rail on side B, e.g. "VCCB"
      type: enum             # push-pull | open-drain | differential | analog
      note: string           # e.g. "One-shot accelerator; not suitable for I2C"
```

Fill this for level shifters, bus switches, muxes, transceivers and isolators.
A part with a single fixed path (a USB-UART bridge) can omit it — the pinout
already says everything.

### Direction and enable control

Record direction-control and output-enable pins in `schematic.pinout` with
their polarity, and put the rule in `schematic.design_checks`: which pin
selects which direction, what a floating enable does, and whether the part is
safe when one supply is present and the other is not (partial-power-down
behaviour, `Ioff`).

### Level translation

`schematic.supply` must list both domains separately with the required
relationship between them, e.g. "VCCA must be less than or equal to VCCB".
Where a translator is direction-controlled versus auto-sensing, say so in
`software.interface.note` — auto-sensing translators cannot be used for every
bus, and that is a schematic-level decision.
