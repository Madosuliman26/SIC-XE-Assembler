symtab={}
locctr=[]
obj=[]

label=[]
instruction=[]
operand=[]

#T record
items=[]
#list of errors
errors=[]
#H record
prog=[]

f1 = {
    "FIX": "C4", "FLOAT": "C0", "HIO": "F4",
    "NORM": "C8", "SIO": "F0", "TIO": "F8",
}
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
f5 = {
    "ADDK": "F8", "SUBK": "F9"
}
registers = {
    "A": "0", "X": "1", "L": "2", "B": "3",
    "S": "4", "T": "5", "F": "6",
}

def openfile(file):
    with open(file,"r") as file:
        for line in file:
            l=line.split()

            if line[0].isspace():
                label.append("")
                instruction.append(l[0])
                operand.append(l[1] if len(l) > 1 else "")
            else:
                label.append(l[0])
                instruction.append(l[1])
                operand.append(l[2] if len(l)>2 else "")

#f5
def check_constant(value):
    if value < 0 or value > 255:
        raise ValueError("format 5: constant must be 0..255")

#f5
def check_register(value):
    if value not in registers or value=="F":
        raise ValueError("format 5: invalid register")

def one_pass():
    count=int(operand[0],16)
    prog["start"]=count

    for i, inst in enumerate(instruction):
        objcode=""
        kind="NONE"
        size=0
        bad=False
        pending=""
        locctr.append(count)

        #define the label before assembling the line
        if label[i]!="" and inst!="START":
            name=label[i]
            if name in symtab and symtab[name]["defined"]:
                errors.append((i+1,"duplicate label "+name))
                bad=True
            elif name in symtab:
                symtab[name]["addr"]=count
                symtab[name]["defined"]=True
                #Phase 2: write the correction records for symtab[name]["refs"] here
            else:
                symtab[name]={"addr":count,"defined":True,"refs":[]}

        #START and END
        if inst=="START":
            prog["name"]=label[i]
        elif inst=="END":
            prog["length"]=count-prog["start"]
            for name in symtab:
                if not symtab[name]["defined"]:
                    errors.append((i+1,"undefined symbol "+name))

        #format 1
        elif inst in f1:
            objcode=f1[inst]
            size=1

        #format 2
        elif inst in f2:
            size=2
            try:
                parts=operand[i].split(",")
                a=parts[0].strip()
                if len(parts)==2:
                    b=parts[1].strip()
                else:
                    b="0"
                if a in registers:
                    a=int(registers[a],16)
                else:
                    a=int(a)
                if b in registers:
                    b=int(registers[b],16)
                else:
                    b=int(b)
                if inst=="SHIFTL" or inst=="SHIFTR":
                    b=b-1
                if a<0 or a>15 or b<0 or b>15:
                    raise ValueError("value must fit in one hex digit")
                objcode=f2[inst]+f"{a:01X}"+f"{b:01X}"
            except ValueError as e:
                errors.append((i+1,"bad operand ("+str(e)+")"))

        #format 5
        elif inst in f5:
            size=3
            try:
                parts=operand[i].split(",")
                if len(parts)!=2:
                    raise ValueError("bad operand")
                a=parts[0].strip()
                b=int(parts[1].strip())
                if a not in ["A","X","L","B","S","T"]:
                    raise ValueError("format 5: invalid register")
                if b<0 or b>255:
                    raise ValueError("format 5: constant must be 0..255")
                objcode=f5[inst]+registers[a]+"0"+f"{b:02X}"
            except ValueError as e:
                errors.append((i+1,str(e)))

        #format 3 (PC-relative)
        elif inst in f3:
            size=3
            try:
                if inst=="RSUB":
                    objcode=f"{int(f3[inst],16)+3:02X}"+"0000"
                else:
                    op=operand[i].strip()
                    n=1
                    ibit=1
                    x=0
                    p=1
                    if op.startswith("#"):
                        n=0
                        op=op[1:]
                    elif op.startswith("@"):
                        ibit=0
                        op=op[1:]
                    if op.endswith(",X"):
                        x=1
                        op=op[:-2].strip()
                    if op=="":
                        raise ValueError("bad operand")

                    if op.lstrip("-").isdigit():
                        #immediate number, no PC-relative
                        disp=int(op)
                        p=0
                    elif op in symtab and symtab[op]["defined"]:
                        disp=symtab[op]["addr"]-(count+3)
                    else:
                        #forward reference: dummy zeros + remember it
                        if op not in symtab:
                            symtab[op]={"addr":0,"defined":False,"refs":[]}
                        pending=op
                        disp=0
                        kind="DUMMY"

                    if disp<-2048 or disp>2047:
                        raise ValueError("displacement out of range")

                    firstbyte=int(f3[inst],16)+n*2+ibit
                    xbpe=x*8+p*2
                    objcode=f"{firstbyte:02X}"+f"{xbpe:X}"+f"{disp & 0xFFF:03X}"

                    if pending!="":
                        symtab[pending]["refs"].append({"addr":count,"format":3,"code":objcode})
            except ValueError as e:
                errors.append((i+1,str(e)))
                kind="NONE"

        #RESW / RESB
        elif inst=="RESW":
            try:
                size=3*int(operand[i])
            except ValueError:
                errors.append((i+1,"bad operand"))
        elif inst=="RESB":
            try:
                size=int(operand[i])
            except ValueError:
                errors.append((i+1,"bad operand"))

        #WORD (decimal constant)
        elif inst=="WORD":
            size=3
            try:
                objcode=f"{int(operand[i]) & 0xFFFFFF:06X}"
            except ValueError:
                #Phase 2: WORD with a label operand goes here
                errors.append((i+1,"bad operand"))

        #BYTE (odd X digits accepted: a leading 0 is added)
        elif inst=="BYTE":
            try:
                op=operand[i].strip()
                text=op[2:-1]
                if op[0]=="C":
                    size=len(text)
                    for ch in text:
                        objcode+=f"{ord(ch):02X}"
                elif op[0]=="X":
                    int(text,16)
                    if len(text)%2==1:
                        text="0"+text
                    size=len(text)//2
                    objcode=text.upper()
                else:
                    raise ValueError("bad operand")
            except (ValueError,IndexError):
                objcode=""
                errors.append((i+1,"bad operand"))

        else:
            #size is unknown, so LOCCTR does not move
            errors.append((i+1,"unknown instruction "+inst))

        if bad:
            objcode=""
        items.append({"addr":locctr[i],"hex":objcode,"kind":kind})
        count+=size

    for ln, msg in errors:
        print(f"line {ln}: ERROR: {msg}")
            
