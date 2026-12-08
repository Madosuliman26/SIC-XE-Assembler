from dataclasses import dataclass
from optable import lookup
@dataclass
class Line:
    number: int 
    label: str
    prefix:str
    opcode:str
    operand:str
    comment:str
    raw:str
def parse_line(number,raw):
    text=raw.rstrip("\n").ljust(40)
    label = text[0:8].strip()
    prefix = ""
    if text[8] in "+&":
        prefix = text[8]
        opcode = text[9:16].strip()
    else:
        opcode = text[8:16].strip()
    rest = text[16:].split(None, 1)
    operand = rest[0] if rest else ""
    comment = rest[1].strip() if len(rest) > 1 else ""
    return Line(number, label, prefix, opcode, operand, comment, raw)

def instruction_size(line):
    op = line.opcode
    if op in ("START", "END", "LTORG"):
        return 0
    if op == "RESW":
        size = int(line.operand)
        if size < 0:
            raise ValueError("RESW size cannot be negative")
        return 3 * size
    if op == "RESB":
        size = int(line.operand)
        if size < 0:
            raise ValueError("RESB size cannot be negative")
        return size
    if op == "WORD":
        return 3
    if op == "BYTE":
        body = line.operand[2:-1]
        if line.operand.startswith("C"):
            return len(body)
        return (len(body) + 1) // 2
    info = lookup(op)
    if info is None:
        return 0
    fmt = info[1]
    if fmt == "1":
        return 1
    if fmt == "2":
        return 2
    if fmt == "5":
        return 3
    if line.prefix == "+":
        return 4
    return 3

#testing might be deleted
if __name__=="__main__":
    total=0
    with open("TESTFW.txt") as f:
        for i,raw in enumerate(f,1):
            line=parse_line(i,raw)
            size=instruction_size(line)
            print(total,line.opcode,size)
            total+=size
        print("total",total)

