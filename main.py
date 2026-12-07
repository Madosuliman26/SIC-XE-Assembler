import re
from Yassin import *

symtab = {}        # name -> {"addr","defined","refs":[{"addr","format","code"}]}
littab = {}        # text -> {"hex","length","addr","placed","refs":[...]}
locctr = []

label = []
instruction = []
operand = []
prefix = []        # "", "+" or "&"
stmts = []         # original text of each statement (for the trace)
linenos = []       # line number in the source file
prog = {}          # name, start, length, first_exec, entry

f1 = {"FIX": "C4", "FLOAT": "C0", "NORM": "C8"}      # SIO, HIO, TIO are not in this project
f2 = {
    "ADDR": "90", "CLEAR": "B4", "COMPR": "A0", "DIVR": "9C",
    "MULR": "98", "RMO": "AC", "SHIFTL": "A4", "SHIFTR": "A8",
    "SUBR": "94", "SVC": "B0", "TIXR": "B8",
}
f3 = {
    "ADD": "18", "ADDF": "58", "AND": "40", "COMP": "28", "COMPF": "88",
    "DIV": "24", "DIVF": "64", "J": "3C", "JEQ": "30", "JGT": "34",
    "JLT": "38", "JSUB": "48", "LDA": "00", "LDB": "68", "LDCH": "50",
    "LDF": "70", "LDL": "08", "LDS": "6C", "LDT": "74", "LDX": "04",
    "LPS": "D0", "MUL": "20", "MULF": "60", "OR": "44", "RD": "D8",
    "RSUB": "4C", "SSK": "EC", "STA": "0C", "STB": "78", "STCH": "54",
    "STF": "80", "STI": "D4", "STL": "14", "STS": "7C", "STSW": "E8",
    "STT": "84", "STX": "10", "SUB": "1C", "SUBF": "5C", "TD": "E0",
    "TIX": "2C", "WD": "DC",
}
f5 = {"ADDK": "F8", "SUBK": "F9"}
registers = {"A": "0", "X": "1", "L": "2", "B": "3", "S": "4", "T": "5", "F": "6"}
directives = ("START", "END", "LTORG", "RESW", "RESB", "WORD", "BYTE")

TOKEN = re.compile(r"(?:[^\s']|'[^']*')+")      # keeps C'A B' in one piece
NUMBER = re.compile(r"-?\d+")
SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def openfile(path):
    with open(path) as fh:
        for n, raw in enumerate(fh, 1):
            line = raw.rstrip()
            if not line.strip() or line.lstrip().startswith("."):
                continue                                  # blank or comment line
            toks = TOKEN.findall(line)
            for k, t in enumerate(toks):                  # a '.' token starts a comment
                if t.startswith("."):
                    toks = toks[:k]
                    break
            if line[0].isspace():
                lab = ""
            else:
                lab, toks = toks[0], toks[1:]
            op = toks[0] if toks else ""
            pre = ""
            if op[:1] in ("+", "&"):
                pre, op = op[0], op[1:]
            label.append(lab)
            prefix.append(pre)
            instruction.append(op.upper())
            operand.append(toks[1] if len(toks) > 1 else "")
            stmts.append(line)
            linenos.append(n)


# ---------- literals ----------
def literal_hex(text):
    if not re.fullmatch(r"=[CX]'.*'", text):
        raise ValueError("bad operand")
    body = text[3:-1]
    if text[1] == "C":
        if body == "":
            raise ValueError("bad operand")
        return "".join(f"{ord(c):02X}" for c in body)
    try:
        int(body, 16)
    except ValueError:
        raise ValueError("bad operand")
    if len(body) % 2:
        raise ValueError("odd number of hex digits in X'...'")
    return body.upper()

def new_literal(text):
    h = literal_hex(text)
    return {"hex": h, "length": len(h) // 2, "addr": None, "placed": False, "refs": []}

def place_pool(count, line_no):
    """Place every unplaced literal at `count`. Returns (pool size, pool bytes as text)."""
    start, shown, placed = count, "", []
    for text, e in littab.items():
        if not e["placed"]:
            e["addr"], e["placed"] = count, True
            add_item(count, e["hex"])                     # pool bytes: mask 000
            shown += e["hex"]
            count += e["length"]
            placed.append((text, e))
    if placed:
        close_record()
        for text, e in placed:                            # pool order, then reference order
            for ref in e["refs"]:
                code, mask = make_correction(ref, e["addr"])
                if code is None:
                    report_errors(line_no, f"cannot correct reference to {text} at {ref['addr']:06X}")
                else:
                    add_correction(ref["addr"], code, mask)
            e["refs"] = []
    return count - start, shown


# ---------- formats 3, 4, 6 ----------
def assemble_mem(inst, pre, opd, count):
    """Returns (objcode, mask, kind, value, fmt). Raises ValueError(message) on errors."""
    fmt = 4 if pre == "+" else 6 if pre == "&" else 3
    opcode = int(f3[inst], 16)
    op = opd.strip()
    if inst == "RSUB" and op == "":
        return {3: "4F0000", 4: "4F100000", 6: "4C0000"}[fmt], '000', "none", None, fmt
    n, i, x = 1, 1, 0
    if fmt == 6:
        if op.startswith("#"):
            raise ValueError("# (immediate) not allowed in format 6")
        if op.startswith("@"):
            raise ValueError("@ (indirect) not allowed in format 6")
        if op.endswith(",X"):
            raise ValueError(",X (indexed) not allowed in format 6")
    if op.startswith("#"):
        n, op = 0, op[1:]
    elif op.startswith("@"):
        i, op = 0, op[1:]
    if op.endswith(",X"):
        x, op = 1, op[:-2].strip()
    if op == "":
        raise ValueError("bad operand")

    if NUMBER.fullmatch(op):
        kind, val = "const", int(op)
    elif op.startswith("="):
        e = littab.get(op)
        if e is None:
            literal_hex(op)                               # validates the literal text
            kind, val = "forward_lit", op
        elif e["placed"]:
            kind, val = "final", e["addr"]
        else:
            kind, val = "forward_lit", op
    elif SYMBOL.fullmatch(op):
        s = symtab.get(op)
        if s and s["defined"]:
            kind, val = "final", s["addr"]
        else:
            kind, val = "forward_sym", op
    else:
        raise ValueError("bad operand")

    dummy = kind.startswith("forward")
    mask = '000'
    if fmt == 3:
        p = 1
        if kind == "const":
            disp, p = val, 0
        elif dummy:
            disp = 0
        else:
            disp = val - (count + 3)
        if disp < -2048 or disp > 2047:
            raise ValueError("format 3 displacement out of range")
        code = f"{opcode + n*2 + i:02X}{x*8 + p*2:X}{disp & 0xFFF:03X}"
    elif fmt == 4:
        a = 0 if dummy else val
        if a < 0 or a > 0xFFFFF:
            raise ValueError("format 4 address out of range")
        code = f"{opcode + n*2 + i:02X}{x*8 + 1:X}{a:05X}"
        if kind == "final":
            mask = mask_for(4, True)
    else:
        a = 0 if dummy else val
        if a < 0 or a > 0xFFFF:
            raise ValueError("format 6 address above FFFF")
        code = f"{opcode:02X}{a:04X}"
        if kind == "final":
            mask = mask_for(6, True)
    return code, mask, kind, val, fmt

def add_ref(kind, val, ref):
    if kind == "forward_sym":
        symtab.setdefault(val, {"addr": 0, "defined": False, "refs": []})["refs"].append(ref)
    else:
        if val not in littab:
            littab[val] = new_literal(val)
        littab[val]["refs"].append(ref)


def one_pass():
    count = int(operand[0], 16)
    prog["start"] = count

    for i, inst in enumerate(instruction):
        pre, opd, line_no = prefix[i], operand[i], linenos[i]
        objcode, mask, shown = "", '000', None
        size = 0
        bad = False
        locctr.append(count)

        # define the label before assembling the line
        if label[i] != "" and inst != "START":
            name = label[i]
            if name in symtab and symtab[name]["defined"]:
                report_errors(line_no, "duplicate label " + name)
                bad = True
            elif name in symtab:
                symtab[name]["addr"] = count
                symtab[name]["defined"] = True
                apply_corrections(name, symtab, line_no)
            else:
                symtab[name] = {"addr": count, "defined": True, "refs": []}

        if pre and (inst in directives or inst in f1 or inst in f2 or inst in f5):
            report_errors(line_no, f"wrong prefix {pre} on {inst}")
            bad = True

        if inst in f1 or inst in f2 or inst in f3 or inst in f5:
            prog.setdefault("first_exec", count)

        # START and END
        if inst == "START":
            prog["name"] = label[i]

        elif inst == "END":
            pool_size, shown = place_pool(count, line_no)
            count += pool_size
            prog["length"] = count - prog["start"]
            o = opd.strip()
            if o:
                s = symtab.get(o)
                if s and s["defined"]:
                    prog["entry"] = s["addr"]
                else:
                    prog["entry"] = prog["start"]
            else:
                prog["entry"] = prog.get("first_exec", prog["start"])
            for name in symtab:
                if not symtab[name]["defined"]:
                    report_errors(line_no, "undefined symbol " + name)
            if o and o not in symtab:
                report_errors(line_no, "undefined symbol " + o)

        elif inst == "LTORG":
            size, shown = place_pool(count, line_no)

        # format 1
        elif inst in f1:
            objcode = f1[inst]
            size = 1

        # format 2
        elif inst in f2:
            size = 2
            try:
                parts = opd.split(",")
                a = parts[0].strip()
                b = parts[1].strip() if len(parts) == 2 else "0"
                a = int(registers[a], 16) if a in registers else int(a)
                b = int(registers[b], 16) if b in registers else int(b)
                if inst in ("SHIFTL", "SHIFTR"):
                    b = b - 1
                if a < 0 or a > 15 or b < 0 or b > 15:
                    raise ValueError("value must fit in one hex digit")
                objcode = f2[inst] + f"{a:01X}" + f"{b:01X}"
            except ValueError as e:
                report_errors(line_no, "bad operand (" + str(e) + ")")

        # format 5
        elif inst in f5:
            size = 3
            try:
                parts = opd.split(",")
                if len(parts) != 2:
                    raise ValueError("bad operand")
                a = parts[0].strip()
                b = int(parts[1].strip())
                if a not in ["A", "X", "L", "B", "S", "T"]:
                    raise ValueError("format 5: invalid register")
                if b < 0 or b > 255:
                    raise ValueError("format 5: constant must be 0..255")
                objcode = f5[inst] + registers[a] + "0" + f"{b:02X}"
            except ValueError as e:
                report_errors(line_no, str(e))

        # formats 3, 4 (+) and 6 (&)
        elif inst in f3:
            size = 4 if pre == "+" else 3
            try:
                objcode, mask, kind, val, fmt = assemble_mem(inst, pre, opd, count)
                if kind.startswith("forward") and not bad:
                    add_ref(kind, val, {"addr": count, "format": fmt, "code": objcode})
            except ValueError as e:
                report_errors(line_no, str(e))

        # RESW / RESB
        elif inst == "RESW":
            try:
                size = 3 * int(opd)
            except ValueError:
                report_errors(line_no, "bad operand")
        elif inst == "RESB":
            try:
                size = int(opd)
            except ValueError:
                report_errors(line_no, "bad operand")

        # WORD (decimal constant or label)
        elif inst == "WORD":
            size = 3
            o = opd.strip()
            if NUMBER.fullmatch(o):
                objcode = f"{int(o) & 0xFFFFFF:06X}"
            elif SYMBOL.fullmatch(o):
                s = symtab.get(o)
                if s and s["defined"]:
                    objcode, mask = f"{s['addr']:06X}", mask_for('WORD', True)
                else:
                    objcode = "000000"
                    if not bad:
                        add_ref("forward_sym", o, {"addr": count, "format": "WORD", "code": objcode})
            else:
                report_errors(line_no, "bad operand")

        # BYTE
        elif inst == "BYTE":
            o = opd.strip()
            try:
                if len(o) < 3 or o[0] not in "CX" or o[1] != "'" or o[-1] != "'":
                    raise ValueError("bad operand")
                text = o[2:-1]
                if o[0] == "C":
                    if text == "":
                        raise ValueError("bad operand")
                    size = len(text)
                    objcode = "".join(f"{ord(ch):02X}" for ch in text)
                else:
                    int(text, 16)
                    size = (len(text) + 1) // 2
                    if len(text) % 2:
                        raise ValueError("odd number of hex digits in X'...'")
                    objcode = text.upper()
            except ValueError as e:
                msg = str(e)
                if not msg.startswith(("bad operand", "odd number")):
                    msg = "bad operand"
                report_errors(line_no, msg)
                objcode = ""

        else:
            # size is unknown, so LOCCTR does not move
            report_errors(line_no, "unknown instruction " + (pre + inst))

        if bad:
            objcode, mask = "", '000'
        after_line(line_no, locctr[i], stmts[i], inst, opd, objcode, symtab, prog, littab, mask, shown)
        count += size
        if inst == "END":
            break


if __name__ == "__main__":
    import sys
    src = sys.argv[1] if len(sys.argv) > 1 else "TESTFW.txt"
    openfile(src)
    one_pass()
    write_outputs(prog, "TESTFW_student_obj.txt", "TESTFW_student_trace.txt")
    print("Done: wrote TESTFW_student_obj.txt and TESTFW_student_trace.txt")
    