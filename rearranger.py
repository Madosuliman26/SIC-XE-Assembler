import re
from dataclasses import replace
from optable import lookup
from parser import parse_line, instruction_size
from literal import LiteralTable

DISP_MIN, DISP_MAX = -2048, 2047


def is_variable(line):
    """Labeled RESW, RESB, BYTE, or WORD with a decimal constant."""
    if not line.label:
        return False
    if line.opcode in ("RESW", "RESB", "BYTE"):
        return True
    return line.opcode == "WORD" and re.fullmatch(r"-?\d+", line.operand) is not None


def layout(lines):
    """Work out the address of every line, every label, and the literal pools."""
    addrs, symbols, lits = [], {}, LiteralTable()
    locctr = 0
    for idx, line in enumerate(lines):
        if line.opcode == "START":
            try:
                locctr = int(line.operand, 16)
            except ValueError:
                locctr = 0
        addrs.append(locctr)
        if line.label:
            symbols.setdefault(line.label, locctr)
        if line.operand.startswith("=") and lookup(line.opcode):
            try:
                lits.use(line.operand, idx)
            except ValueError:
                pass                      # bad literal: reported elsewhere
        if line.opcode in ("LTORG", "END"):
            locctr, _ = lits.place_pool(locctr)
        else:
            try:
                locctr += instruction_size(line)
            except (ValueError, IndexError):
                pass
    return addrs, symbols, lits


def format3_displacements(lines):
    """For every format 3 instruction that refers to a symbol or literal,
    return {line index: displacement}."""
    addrs, symbols, lits = layout(lines)
    result = {}
    for idx, line in enumerate(lines):
        info = lookup(line.opcode)
        if not info or info[1] != "3/4" or line.prefix:
            continue                      # not format 3
        if line.operand.startswith("="):
            entry = lits.entries.get(line.operand)
            target = entry.address if entry else None
        else:
            name = line.operand.split(",")[0].lstrip("#@")
            target = symbols.get(name)
        if target is not None:
            result[idx] = target - (addrs[idx] + 3)
    return result


def build(lines, moved):
    """Put the moved variables (in original order) right after START."""
    start = next((i for i, l in enumerate(lines) if l.opcode == "START"), -1)
    if start < 0:
        return list(lines)
    moved_lines = [lines[i] for i in sorted(moved)]
    rest = [l for i, l in enumerate(lines) if i not in moved]
    return rest[:start + 1] + moved_lines + rest[start + 1:]


def first_broken(candidate, original_ok):
    """First format 3 instruction that was in range and now is not."""
    now = format3_displacements(candidate)
    for idx, line in enumerate(candidate):
        if id(line) in original_ok and idx in now:
            if not DISP_MIN <= now[idx] <= DISP_MAX:
                return line, now[idx]
    return None


def rearrange(lines):
    """Return (rearranged_lines, report_lines). `lines` are parsed Line objects."""
    original = format3_displacements(lines)
    original_ok = {id(lines[i]) for i, d in original.items() if DISP_MIN <= d <= DISP_MAX}

    moved, report = [], []
    for i, line in enumerate(lines):
        if is_variable(line):
            broken = first_broken(build(lines, moved + [i]), original_ok)
            if broken:
                blocker, disp = broken
                report.append(f"{line.label:8} {line.opcode:5} NOT moved: "
                              f"line {blocker.number} ({blocker.opcode} {blocker.operand}) "
                              f"would be out of range (displacement {disp})")
            else:
                moved.append(i)
        elif line.label and line.opcode == "WORD":
            report.append(f"{line.label:8} WORD  NOT moved: WORD with a label operand stays")
        elif line.opcode in ("RESW", "RESB", "BYTE", "WORD") and not line.label:
            report.append(f"(unlabeled {line.opcode} at line {line.number} stays in place)")

    result = build(lines, moved)
    final = []
    for i in moved:
        pos = next(k for k, l in enumerate(result) if l is lines[i])
        note = "moved" if pos != i else "moved (already in that position)"
        final.append(f"{lines[i].label:8} {lines[i].opcode:5} {note}")
    report = final + report
    renumbered = [replace(l, number=k + 1) for k, l in enumerate(result)]
    return renumbered, ["REARRANGEMENT REPORT"] + report


def read_source(path):
    with open(path) as f:
        return [parse_line(i, raw) for i, raw in enumerate(f, 1)]


def write_rearranged(path, lines):
    with open(path, "w") as f:
        for l in lines:
            f.write(l.raw.rstrip("\n") + "\n")


if __name__ == "__main__":
    import sys
    src = sys.argv[1] if len(sys.argv) > 1 else "TESTFW.txt"
    new_lines, report = rearrange(read_source(src))
    out = src.rsplit(".", 1)[0] + "_rearranged.txt"
    write_rearranged(out, new_lines)
    print("\n".join(report))
    print("written to", out)