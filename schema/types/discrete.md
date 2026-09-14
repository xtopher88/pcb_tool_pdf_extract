## `discrete` — type-specific fields

A discrete has no supply rail and no firmware. Its profile is its ratings, its
pin function, and what it needs around it.

### `schematic.discrete` — device ratings

```yaml
  discrete:
    device_type: enum        # nmos | pmos | npn | pnp | diode | schottky | zener |
                             # tvs | led | optocoupler | thyristor | triac
    channels: int            # e.g. 2 for a dual MOSFET; omit when 1
    ratings:                 # Fill the rows that apply to this device type
      vds_max: string        # MOSFET: drain-source voltage
      vgs_max: string        # MOSFET: gate-source voltage
      id_continuous: string  # MOSFET: continuous drain current, at a stated Ta/Tc
      id_pulsed: string
      rds_on: string         # MOSFET: at a stated VGS and ID, e.g. "45 mOhm at VGS=4.5V, ID=1A"
      vgs_threshold: string  # MOSFET: Vth range, at a stated ID
      qg: string             # MOSFET: total gate charge
      body_diode: string     # MOSFET: Vsd and reverse recovery
      vceo_max: string       # BJT: collector-emitter voltage
      ic_continuous: string  # BJT: collector current
      hfe: string            # BJT: gain range at a stated IC
      vce_sat: string        # BJT: saturation voltage at a stated IC/IB
      vr_max: string         # Diode: reverse voltage
      if_average: string     # Diode/LED: forward current
      vf: string             # Diode/LED: forward voltage at a stated IF
      trr: string            # Diode: reverse recovery time
      ir_leakage: string     # Diode: reverse leakage at a stated VR
      vbr: string            # Zener/TVS: breakdown voltage
      vclamp: string         # TVS: clamping voltage at a stated Ipp
      capacitance: string    # TVS/diode: junction capacitance, for signal lines
      ctr: string            # Optocoupler: current transfer ratio at a stated IF
      isolation_voltage: string  # Optocoupler
      wavelength: string     # LED: dominant wavelength
      luminous_intensity: string  # LED
    power_dissipation: string   # At a stated mounting condition
    logic_level: bool           # MOSFET: fully enhanced at VGS <= 4.5 V
```

For a MOSFET, `rds_on` and `vgs_threshold` are only meaningful with the VGS
they were measured at — always keep the condition in the string. A logic-level
part that a schematic drives from 3.3 V is a check that fails silently when the
condition is dropped.

### Pin function

`schematic.pinout` for a discrete names what each pin *is* (`G`, `D`, `S`,
`A`, `K`, `B`, `C`, `E`), using `ANALOG` or `IN`/`OUT` for `type`. Where the
package has a tab or exposed pad tied to a terminal, say which one — that is a
routing and clearance constraint, not a detail.
