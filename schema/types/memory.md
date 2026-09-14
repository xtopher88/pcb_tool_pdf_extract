## `memory` — type-specific fields

### `software.memory_organization` — capacity and erase geometry

```yaml
  memory_organization:
    capacity: string         # As the datasheet states it, e.g. "16 Mbit (2 MB)"
    addressing: string       # e.g. "24-bit byte address", "3-byte / 4-byte mode"
    page_size: string        # Program granularity, e.g. "256 bytes"
    sector_size: string      # Smallest erase unit, e.g. "4 KB"
    block_sizes: [string]    # Larger erase units, e.g. ["32KB", "64KB"]
    id:
      jedec: string          # Manufacturer + device ID bytes, e.g. "0xef 0x40 0x15"
      command: string        # Command that returns it, e.g. "READ_JEDEC_ID (0x9f)"
      unique_id: string      # Factory unique ID, when present
    timing:
      page_program_ms: float
      sector_erase_ms: float
      block_erase_ms: float
      chip_erase_ms: float
      note: string           # Typical vs maximum, when both are given
    endurance: string        # e.g. "100k program/erase cycles per sector"
    retention: string        # e.g. "20 years"
    write_protect:
      pins: [string]         # e.g. ["WP#", "HOLD#"]
      mechanism: string      # Status-register block protection, OTP lock, etc.
```

Erase granularity and page size are the two facts a driver is wrong without: a
filesystem that assumes a 4 KB sector on a part with 64 KB blocks corrupts on
its first erase.

### Interface

`software.interface` records the bus and its modes: single/dual/quad SPI,
supported SPI modes (usually 0 and 3), maximum clock at each supply voltage,
and whether continuous read or XIP mode exists. Note in `schematic.design_checks`
any pin that doubles as a data line in quad mode (`WP#`/`IO2`, `HOLD#`/`IO3`)
— pulling one of those to a fixed level is a common schematic error.
