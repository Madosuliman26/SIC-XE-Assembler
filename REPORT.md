# Submission Report

## Project

SIC/XE assembler implementation

## Deliverables

1. Source code:
   - `main.py`
   - `rearranger.py`
   - `assembler.py`
   - `Yassin.py`
   - `parser.py`
   - `literal.py`
   - `optable.py`
   - `gui.py`
   - `test_assembly_errors.py`
2. `TESTFW_student_obj.txt`: object H, T, and E records for `TESTFW.txt`.
3. `TESTFW_student_rearranged.txt`: rearranged R1 source for `TESTFW.txt`.
4. `README.md`: build and run instructions.
5. `REPORT.md`: this report.
6. `gui.py`: graphical interface for entering source code, displaying H/T/E records, showing a compact per-line trace, displaying the rearranged source, and surfacing assembly errors.

The GUI is submitted as the bonus alternative to the textual R7 trace file. Its output tabs show H/T/E records, a compact trace, and the rearranged source; the submission does not include or generate a separate trace file by default. Recoverable errors do not hide H/T/E records from valid statements.

## Assembly Run

The submission outputs were generated with:

```powershell
python main.py TESTFW.txt
```

The final object program has a start address of `000000`, program length `000028`, and entry address `000008`.
