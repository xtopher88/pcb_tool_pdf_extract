## `logic` — type-specific fields

### `schematic.logic` — function and thresholds

```yaml
  logic:
    family: string           # e.g. "74LVC", "74HC", "74AHCT"
    function: string         # e.g. "single 2-input NAND", "8-bit shift register"
    channels: int            # Independent gates/channels in the package
    output_type: enum        # push-pull | open-drain | 3-state
    truth_table:             # Omit for parts where it adds nothing (a buffer)
      - inputs: string       # e.g. "A=0, B=1, OE=0"
        outputs: string      # e.g. "Y=1"
    thresholds:
      vih: string            # e.g. "2.0 V at VCC=3.3 V"
      vil: string
      voh: string            # At a stated output current
      vol: string
      hysteresis: string     # Schmitt inputs only
    propagation_delay: string   # Typ/max at a stated VCC and load
    output_current: string      # IOH/IOL drive
    input_tolerance: string     # e.g. "5 V tolerant inputs at VCC=3.3 V"
    unused_inputs: string       # What the datasheet says to do with them
```

`thresholds` and `input_tolerance` are why a logic part is in a profile at
all: level compatibility between a 3.3 V driver and a 5 V receiver is decided
by VIH, and an HC part driven from 3.3 V fails that check where an HCT part
passes it. `unused_inputs` catches the other common error — a CMOS input left
floating.
