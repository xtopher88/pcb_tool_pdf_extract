## `passive` — type-specific fields

Resistors, capacitors, inductors, ferrite beads, fuses and PTCs, varistors and
the networks built from them. Nothing with a semiconductor junction belongs
here — a TVS is `discrete`, a crystal is `clock`, a switch is
`electromechanical`.

Passive datasheets usually cover a whole series. Record the series in
`component.part_number` and the per-value data in `schematic.passive.series`
rather than inventing one line item.

### `schematic.passive` — value and ratings

```yaml
  passive:
    kind: enum               # resistor | capacitor | inductor | ferrite | fuse |
                             # ptc | varistor | network | choke
    value: string            # e.g. "10k", "100nF", "4.7uH", "600 ohm at 100 MHz"
    tolerance: string        # e.g. "+/-1%"
    ratings:
      voltage: string        # Rated voltage
      current: string        # Rated / saturation / hold current
      power: string          # Rated power at a stated temperature
      temperature_range: string
      temperature_coefficient: string  # e.g. "X7R", "+/-100 ppm/degC"
    characteristics:
      dielectric: string     # Capacitor: X7R, C0G/NP0, electrolytic, tantalum
      dc_bias: string        # Capacitor: derating vs applied voltage
      esr: string
      saturation_current: string   # Inductor
      dcr: string                  # Inductor: DC resistance
      impedance_curve: string      # Ferrite: impedance at frequency, R/X split
      trip_current: string         # Fuse/PTC: hold and trip currents
      trip_time: string
      clamping_voltage: string     # Varistor
    series:                  # When the datasheet covers a range of values
      - value: string
        part_suffix: string  # The ordering code that selects this value
        tolerance: string
        rating: string
```

`dc_bias` matters more than tolerance for ceramic capacitors: a 10 uF X5R
0603 at 5 V can be under 3 uF in circuit, which turns a decoupling check into
a wrong answer. Record it whenever the datasheet gives a curve or a figure.
