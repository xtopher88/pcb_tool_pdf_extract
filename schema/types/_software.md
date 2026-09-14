## `software` block — interface and firmware

Shown for part types that a driver is written against. A part with no digital
interface (a MOSFET, a connector, a crystal) has no `software` block at all.

### `software.interface` — communication protocol

```yaml
software:
  interface:
    protocol: enum           # I2C | SPI | I2C_SPI | QSPI | UART | USB | CAN |
                             # 1-Wire | PWM | parallel | SWD | JTAG | analog
    max_clock:
      value: int
      unit: enum             # kHz | MHz
    logic_level:
      value: float
      unit: V
    spi_mode: int            # SPI only: CPOL/CPHA mode number (0-3)
    spi_bit_order: enum      # SPI only: "MSB" | "LSB"
    spi_word_size: int       # SPI only: bits per word, typically 8
    i2c_supports_10bit: bool # I2C only: true if 10-bit addressing supported
    note: string             # e.g. "SPI and I2C selected by the PS pin at reset"
```

### `software.addressing` — I2C/SPI device addressing

```yaml
  addressing:
    default: string          # Default address in hex, e.g. "0x14"
    alternate: string        # Alternate address if an address pin exists
    range: string            # For configurable address ICs, e.g. "0x70-0x77"
    config_pin: string       # Pin name that selects the address
    config_table:            # Optional: full table when there are >2 options
      - pin_state: string    # e.g. "GND" | "VDD" | "float"
        address: string
    note: string
```

### `software.interrupt` — interrupt output behaviour

```yaml
  interrupt:
    pins:
      - name: string
        active: enum         # "high" | "low"
        type: enum           # "push-pull" | "open-drain"
        latched: bool        # true if it latches until cleared
        clear_method: string # "read_status" | "read_data" | "write_clear"
        sources: [string]    # Events that trigger this interrupt
```

### `software.registers` — register map

```yaml
  registers:
    - addr: string           # Hex address, e.g. "0x00"
      name: string           # Register name exactly as in the datasheet
      access: enum           # R | W | RW | RC (read-clear)
      reset: string          # Reset value in hex
      description: string
      fields:                # Optional: bit-field breakdown
        - bits: string       # Bit range, e.g. "7:4" or "0"
          name: string
          access: enum       # R | W | RW
          reset: string
          description: string
          values:            # Optional: enumerated values
            - value: string  # e.g. "0b00"
              meaning: string
```

### `software.init_sequence` — power-on initialisation

```yaml
  init_sequence:
    - step: int
      action: enum           # power_on | delay | write | read | verify |
                             # command | assert
      register: string       # Register name (write/read/verify)
      command: string        # Command name or opcode (command action)
      value: string          # Value to write, hex
      expected: string       # Expected value (verify), hex
      mask: string           # Optional bitmask applied before comparing
      delay_ms: float        # For the delay action
      note: string
```

| Action | Meaning |
|---|---|
| `power_on` | Apply power, wait for POR |
| `delay` | Wait a fixed time |
| `write` | Write a value to a register |
| `read` | Read a register (result used by the next step) |
| `verify` | Read a register and assert the expected value |
| `command` | Issue a command/opcode that is not a register write |
| `assert` | Check a condition, e.g. a pin state |

### `software.driver_notes` — implementation notes

```yaml
  driver_notes:
    - string                 # e.g. "Always verify CHIP_ID before configuring"
```
