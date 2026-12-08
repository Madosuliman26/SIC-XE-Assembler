"""Member C module: object records, cutting rules, masks, error reporter, trace.
Used by main.py (Member B's one_pass loop)."""

MAX_BYTES = 0x1E        # 30 bytes max per T record
SEP = ""                # field separator; TESTFW_obj.txt has none (use "^" if you prefer)

t_records = []          # closed T records, in the order produced
open_start = None       # start address of the open record
open_code = ""          # object code collected so far (hex string)
open_end = None         # address right after the last byte in the open record
errors = []             # error messages (strings) for the trace
trace = []              # lines of the trace file
_final = {"entry": None}


def reset_output_state():
    global t_records, open_start, open_code, open_end, errors, trace, _final
    t_records = []
    open_start = None
    open_code = ""
    open_end = None
    errors = []
    trace = []
    _final = {"entry": None}


# ---------------- records ----------------
def Hrecord(program_name, start_address, program_length):
    return f"H{SEP}{program_name.ljust(6)[:6]}{SEP}{start_address:06X}{SEP}{program_length:06X}"

def Trecord(start_address, object_code, mask):
    return f"T{SEP}{start_address:06X}{SEP}{len(object_code)//2:02X}{SEP}{mask}{SEP}{object_code}"

def Erecord(entry_address):
    return f"E{SEP}{entry_address:06X}"


# ---------------- mask ----------------
def mask_for(fmt, final_address):
    """fmt: 1..6 or 'WORD'. final_address: True if the address field holds a known address."""
    if not final_address:
        return '000'        # dummy zeros, constants, formats 1/2/3/5, BYTE, pool bytes
    if fmt == 4:
        return '01F'
    if fmt == 6:
        return '00F'
    if fmt == 'WORD':
        return '03F'
    return '000'


# ---------------- cutting rules ----------------
def close_record(mask='000'):
    global open_start, open_code, open_end
    if open_code != "":
        t_records.append(Trecord(open_start, open_code, mask))
    open_start = None
    open_code = ""
    open_end = None

def add_item(address, object_code, mask='000'):
    global open_start, open_code, open_end
    if len(object_code) % 2:
        raise ValueError("object code must have an even number of hex digits: " + object_code)
    if open_code != "":
        too_long = (len(open_code) + len(object_code)) // 2 > MAX_BYTES
        gap = address != open_end                 # RESW/RESB or skipped statement
        if too_long or gap:
            close_record()
    if open_code == "":
        open_start = address
    open_code += object_code.upper()
    open_end = address + len(object_code) // 2
    if mask != '000':                             # final address: cut right after
        close_record(mask)

def add_correction(address, object_code, mask='000'):
    close_record()                                # close before corrections
    t_records.append(Trecord(address, object_code.upper(), mask))


# ---------------- errors ----------------
def report_errors(line_no, msg):
    text = f"Error line {line_no}: {msg}"
    print(text)
    errors.append(text)


# ---------------- corrections (B's refs: {'addr','format','code'}) ----------------
def make_correction(ref, target):
    """Returns (hex, mask), or (None, None) if the correction is impossible."""
    fmt, code = ref["format"], ref["code"]
    if fmt == 3:
        disp = target - (ref["addr"] + 3)
        if disp < -2048 or disp > 2047:
            return None, None
        return code[:3] + f"{disp & 0xFFF:03X}", '000'
    if fmt == 4:
        if target > 0xFFFFF:
            return None, None
        return code[:3] + f"{target:05X}", mask_for(4, True)
    if fmt == 6:
        if target > 0xFFFF:
            return None, None
        return code[:2] + f"{target:04X}", mask_for(6, True)
    if fmt == 'WORD':
        return f"{target:06X}", mask_for('WORD', True)
    return None, None

def apply_corrections(name, symtab, line_no):
    """Call when label `name` is reached and its address has been set."""
    close_record()
    entry = symtab[name]
    for ref in entry["refs"]:
        code, mask = make_correction(ref, entry["addr"])
        if code is None:
            report_errors(line_no, f"cannot correct reference to {name} at {ref['addr']:06X}")
        else:
            add_correction(ref["addr"], code, mask)
    entry["refs"] = []


# ---------------- trace ----------------
def records_so_far(prog, final=False):
    length = prog.get("length", 0) if final else 0
    lines = [Hrecord(prog.get("name", ""), prog.get("start", 0), length)] + t_records
    if open_code != "":
        lines.append(Trecord(open_start, open_code, '000') + "   <-- OPEN")
    if final and _final["entry"] is not None:
        lines.append(Erecord(_final["entry"]))
    return lines

def symtab_lines(symtab):
    out = ["      SYMTAB:"]
    if not symtab:
        out.append("        (empty)")
    for name, e in symtab.items():
        addr = f"{e['addr']:06X}" if e["defined"] else "------"
        state = "defined" if e["defined"] else "UNDEFINED"
        refs = ",".join(f"{r['addr']:06X}" for r in e["refs"]) or "-"
        out.append(f"        {name:<8}{addr}  {state:<10} pending: {refs}")
    return out

def littab_lines(littab):
    out = ["      LITTAB:"]
    if not littab:
        out.append("        (empty)")
    for text, e in littab.items():
        addr = f"{e['addr']:06X}" if e["placed"] else "------"
        state = "placed" if e["placed"] else "not placed"
        refs = ",".join(f"{r['addr']:06X}" for r in e["refs"]) or "-"
        out.append(f"        {text:<10}len {e['length']}  {addr}  {state:<10} pending: {refs}")
    return out

def trace_state(line_no, locctr, statement, object_code, symtab, littab, record_lines):
    trace.append(f"{line_no:>3}  {locctr:06X}  {statement:<30} {object_code}")
    trace.extend(symtab_lines(symtab))
    trace.extend(littab_lines(littab))
    trace.append("      RECORDS:")
    trace.extend("        " + r for r in record_lines)
    trace.append("")


# ---------------- ONE call per line from main.py ----------------
def after_line(line_no, addr, stmt, inst, opd, objcode, symtab, prog,
               littab=None, mask='000', shown=None):
    """Adds the line's object code to the T record, then writes the trace block.
    shown: text for the object-code column (e.g. the pool bytes on LTORG/END)."""
    if objcode == "":
        close_record()                         # RESW/RESB, START, END, error: no bytes
    else:
        add_item(addr, objcode, mask)
    final = (inst == "END")
    if final:
        close_record()
        _final["entry"] = prog.get("entry", prog.get("start", 0))
    trace_state(line_no, addr, stmt, shown if shown is not None else objcode,
                symtab, littab or {}, records_so_far(prog, final))

def object_lines(prog):
    return ([Hrecord(prog.get("name", ""), prog.get("start", 0), prog.get("length", 0))]
            + t_records + [Erecord(_final["entry"] or 0)])

def write_outputs(prog, obj_path, trace_path=None, rearrangement_report=()):
    with open(obj_path, "w") as f:
        f.write("\n".join(object_lines(prog)) + "\n")
    if trace_path is not None:
        with open(trace_path, "w") as f:
            if rearrangement_report:
                f.write("REARRANGEMENT REPORT:\n" + "\n".join(rearrangement_report) + "\n\n")
            f.write("\n".join(trace) + "\n")
            if errors:
                f.write("ERRORS:\n" + "\n".join(errors) + "\n")


if __name__ == "__main__":
    add_item(0x1003, '010005')
    add_item(0x1006, '0F100000')
    add_item(0x100A, '0F101000', '01F')
    print(t_records[0])   # T0010030B01F0100050F1000000F101000