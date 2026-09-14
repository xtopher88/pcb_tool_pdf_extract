## `display` — type-specific fields

Covers both the controller IC and the module built around one. When the
datasheet is a module, record the module's part number in `component` and the
controller in `schematic.display.controller`.

### `schematic.display` — panel and drive

```yaml
  display:
    technology: enum         # LCD-STN | LCD-TFT | OLED | e-paper | LED-segment | LED-matrix
    controller: string       # Controller IC, e.g. "ST7567"
    resolution: string       # e.g. "128x64", "132x65 dots"
    colours: string          # e.g. "monochrome", "65k (RGB565)"
    interfaces: [string]     # Selectable interfaces, e.g. ["8-bit 6800", "8-bit 8080", "4-wire SPI"]
    interface_select:        # Pins that choose between them
      - pins: string         # e.g. "PS1=1, PS2=0"
        selects: string      # e.g. "4-wire SPI"
    bias:
      supply_pins: [string]  # e.g. ["VLCD", "V0", "VOUT"]
      generation: string     # "internal charge pump" | "external"
      external_caps: string  # Charge-pump capacitors the datasheet requires
      voltage: string        # LCD drive voltage range
      contrast_control: string  # Command or register that sets contrast/EV
      bias_ratio: string     # e.g. "1/9 bias, 1/65 duty"
    backlight:
      type: string           # e.g. "white LED, 4 in parallel"
      pins: [string]
      forward_voltage: string
      current: string
      drive: string          # e.g. "external constant-current driver required"
    reset:
      pin: string
      active: enum           # "high" | "low"
      min_pulse: string
    temperature_range: string   # Operating range of the panel, often narrower than the IC
```

The charge-pump capacitors and the contrast/bias settings are the two things a
display fails on: a missing capacitor gives no image, and a bias value copied
from a different panel gives a washed-out one.

### Initialisation

`software.init_sequence` for a display is the part firmware authors actually
copy. Record the vendor's recommended power-on sequence in order — reset
pulse, bias/EV/contrast setup, segment and common direction, display on —
using the `command` action with the opcode from `software.command_set`.
