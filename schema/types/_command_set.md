### `software.command_set` — opcode-driven devices

For parts driven by commands rather than by addressed registers: serial flash
and EEPROM, display controllers. Record the commands a driver actually issues —
identification, read, write/program, erase, status, power state, and the
display-specific setup commands — not every opcode in the table.

```yaml
  command_set:
    - name: string           # Command name as in the datasheet, e.g. "READ_ID"
      opcode: string         # Hex opcode, e.g. "0x9f"
      args: string           # Argument shape, e.g. "24-bit address + data"
      returns: string        # What the device returns, e.g. "3 bytes: mfr, type, capacity"
      dummy_cycles: int      # Omit when none
      max_time_ms: float     # Worst-case execution time, when specified
      description: string
```
