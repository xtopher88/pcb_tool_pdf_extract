## `connector` — type-specific fields

A connector has no supply and no firmware; its datasheet is mostly mechanical,
and that is exactly the part a schematic and layout review needs.

### `schematic.connector` — mating, ratings and mounting

```yaml
  connector:
    family: string           # e.g. "USB Type-C receptacle", "2.54mm pin header"
    gender: enum             # receptacle | plug | socket | header | jack
    positions: int           # Contact count, e.g. 24
    rows: int
    pitch: string            # Contact pitch, e.g. "0.5mm"
    mounting: enum           # smt | through-hole | hybrid | panel | cable
    orientation: enum        # vertical | right-angle | mid-mount | edge
    ratings:
      current_per_contact: string   # e.g. "0.5 A signal, 5 A VBUS"
      voltage: string
      contact_resistance: string
      insulation_resistance: string
      withstanding_voltage: string
      temperature_range: string
      durability: string     # Mating cycles, e.g. "10,000 cycles"
      insertion_force: string
      extraction_force: string
    shield:
      present: bool
      pins: [string]         # Shell/shield tabs
      recommendation: string # How the datasheet says to terminate the shield
    keying: string           # Polarisation or keying feature
    footprint_note: string   # Recommended land pattern, hole sizes, cutout
```

### Pinout

`schematic.pinout` carries the contact assignment: contact designation as
printed (`A1`, `B12`, `1`), the signal name, and `type` from the usual pin-type
list (`PWR` for VBUS, `GND` for ground and shell, `BIDIR` for differential
pairs). For a standard connector, name the signals from the standard the
datasheet cites; do not invent an assignment the drawing does not show.

### What the board must add

`schematic.required_external` is where the connector's real design content
lives: CC pull-down resistors and their value for a USB-C sink, ESD protection
on exposed contacts, VBUS bulk capacitance, shield-to-ground coupling
capacitor or ferrite, and any mounting or retention hardware the drawing
requires. Give the reason with each one.
