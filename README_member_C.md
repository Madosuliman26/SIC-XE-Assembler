# Member C module: object records and error reporter

This file builds the **H, T and E records** of the object program and collects **error messages**.
It does not read the source or encode instructions. It only receives finished object code from the
main assembler loop and decides how to lay it out in T records.

File: `Yassin.py` (rename in the imports below if the file has another name)

## How to use it in main.py

Put the file in the same folder as `main.py`, then:

```python
from Yassin import (Hrecord, Trecord, Erecord,
                    add_item, add_correction, close_record,
                    report_errors, t_records, errors)
```

Run `python main.py` from that folder.

## Functions

| Function | What it does |
|---|---|
| `Hrecord(name, start, length)` | Returns the H line. `start` and `length` are **integers**. Name is padded to 6 characters. |
| `Trecord(start, object_code, mask)` | Returns one T line. `object_code` is a hex **string**, `mask` is a string such as `'01F'`. Length (in bytes) is worked out from the object code. |
| `Erecord(entry)` | Returns the E line. `entry` is an integer address. |
| `add_item(address, object_code, mask='000')` | Adds one instruction or data item to the **open** T record. |
| `add_correction(address, object_code, mask='000')` | Closes the open record, then writes one correction as its own T record. |
| `close_record(mask='000')` | Closes the open T record and saves it in `t_records`. Does nothing if nothing is open. |
| `report_errors(line_no, msg)` | Prints `Error line N: msg` on the console and stores it in `errors`. |

Shared lists and state:

- `t_records`: closed T record lines, in the order produced. Write these to the object file between H and E.
- `errors`: all error messages, for the trace file.
- `open_start`, `open_code`: the T record being built right now (the trace should show it marked as open).

## Which mask to pass

The mask is **given by the caller**. This module does not guess it. The default `'000'` applies only to that one call.

| Item | Mask |
|---|---|
| Format 4 with a **final** address (symbol already defined, or literal in a placed pool, including `#label`) | `'01F'` |
| Format 6 with a **final** address | `'00F'` |
| `WORD` holding a **final** address | `'03F'` |
| Everything else: formats 1, 2, 3, 5, `BYTE`, constants (`+LDT #1000`, `WORD 5`), literal pool bytes, anything written with **dummy zeros** (forward references) | `'000'` (default) |
| Correction of a format 3 instruction | `'000'` |
| Correction of a format 4 / format 6 / `WORD` item | `'01F'` / `'00F'` / `'03F'` |

Example:

```python
add_item(0x1003, '010005')              # format 3, mask 000
add_item(0x1006, '0F100000')            # constant, mask 000
add_item(0x100A, '0F101000', '01F')     # format 4, final address: record is cut after it
print(t_records[0])
# T^001003^0B^01F^0100050F1000000F101000   (matches the spec example)
```

## When the record is cut

`add_item` and `add_correction` close the open T record automatically in these cases:

1. **After an item with a non-zero mask** (relocation bit 1), so the mask applies to the last object code in the record.
2. **When the next item would make the record longer than 30 bytes** (`MAX_BYTES = 0x1E`).
3. **Before a correction record** (`add_correction` calls `close_record()` first).

The main loop must close the record in two more cases:

- When it processes `RESW` or `RESB`: call `close_record()` (there is a gap in addresses).
- At `END`: call `close_record()` once so the last open record is written.

## Typical flow in the main loop

```python
# when a symbol is defined (its label is reached):
close_record()                                   # flush the open T record
for ref in symbol_reference_list:                # oldest first
    add_correction(ref_address, corrected_code, mask)

# normal instruction / data:
add_item(address, object_code, mask)             # mask only non-000 for final addresses

# RESW / RESB:
close_record()

# END:
close_record()
lines = [Hrecord(name, start, length)] + t_records + [Erecord(entry)]
```

## Notes

- Object code is always a **hex string** (`'4B102000'`), never an integer. Addresses and lengths are integers and get formatted with `:06X` / `:02X` inside the record functions.
- The cut rule "when a forward reference is encountered" is read here as: flush before correction records. If the instructor says a record must also be cut at the forward-reference item itself, call `close_record()` after adding a dummy-zero item.
- The code at the bottom of the file that prints sample records is only for testing. Keep it under `if __name__ == "__main__":` so it does not run when the file is imported.
