f1={"FIX":"C4","FLOAT":"C0","NORM":"C8"}
f2={"ADDR":"90","CLEAR":"B4","COMPR":"A0","DIVR":"9C","MULR":"98","RMO":"AC",
    "SHIFTL":"A4","SHIFTR":"A8","SUBR":"94","SVC":"B0","TIXR":"B8"}
f3={"ADD":"18","ADDF":"58","AND":"40","COMP":"28","COMPF":"88","DIV":"24","DIVF":"64",
    "J":"3C","JEQ":"30","JGT":"34","JLT":"38","JSUB":"48","LDA":"00","LDB":"68","LDCH":"50",
    "LDF":"70","LDL":"08","LDS":"6C","LDT":"74","LDX":"04","LPS":"D0","MUL":"20","MULF":"60",
    "OR":"44","RD":"D8","RSUB":"4C","SSK":"EC","STA":"0C","STB":"78","STCH":"54","STF":"80",
    "STI":"D4","STL":"14","STS":"7C","STSW":"E8","STT":"84","STX":"10","SUB":"1C","SUBF":"5C",
    "TD":"E0","TIX":"2C","WD":"DC"}
f5={"ADDK":"F8","SUBK":"F9"}
registers={"A":"0","X":"1","L":"2","B":"3","S":"4","T":"5","F":"6","PC":"8","SW":"9"}
directives=["START","END","LTORG","RESW","RESB","WORD","BYTE"]

import re
import Yassin as w          # Member C: records, cutting rules, masks, trace
from parser import instruction_size, parse_line

label=[];instruction=[];operand=[];prefix=[]     # prefix: "", "+" or "&"
stmts=[];linenos=[]          # original statement text and its line number in the file
locctr=[];prog={}
symtab={}    # name -> {"addr","defined","refs":[{"addr","format","code"}]}
littab={}    # text -> {"hex","length","addr","placed","refs":[...]}

# kind -> mask (the mask itself comes from Member C)
masks={"F4_ADDR":w.mask_for(4,True),"F6_ADDR":w.mask_for(6,True),"WORD_ADDR":w.mask_for("WORD",True)}


# ---------------- reading the source ----------------
TOKEN=re.compile(r"(?:[^\s']|'[^']*')+")      # keeps C'A B' in one piece

def openfile(path):
    global label, instruction, operand, prefix, stmts, linenos, locctr, prog
    global symtab, littab
    label=[]; instruction=[]; operand=[]; prefix=[]
    stmts=[]; linenos=[]; locctr=[]; prog={}
    symtab={}
    littab={}
    w.reset_output_state()
    with open(path) as fh:
        for n, raw in enumerate(fh, 1):
            line=raw.rstrip()
            if line.strip()=="" or line.lstrip().startswith("."):
                continue                              # blank or comment line
            toks=TOKEN.findall(line)
            for k, t in enumerate(toks):              # a token starting with . is a comment
                if t.startswith("."):
                    toks=toks[:k]
                    break
            lab=""
            if not line[0].isspace():
                lab=toks[0]
                toks=toks[1:]
            op=toks[0] if len(toks)>0 else ""
            pre=""
            if op[:1] in ("+","&"):
                pre=op[0]
                op=op[1:]
            label.append(lab)
            prefix.append(pre)
            instruction.append(op.upper())
            operand.append(toks[1] if len(toks)>1 else "")
            stmts.append(line)
            linenos.append(n)


# ---------------- small helpers ----------------
def is_name(text):
    return text!="" and text.replace("_","").isalnum() and not text[0].isdigit() and text.isascii()

def add_corrections(refs, target, name, line_no):
    #one correction record per reference, in list order
    for ref in refs:
        code,mask=w.make_correction(ref,target)
        if code is None:
            w.report_errors(line_no,f"cannot correct reference to {name} at {ref['addr']:06X}")
        else:
            w.add_correction(ref["addr"],code,mask)


# ---------------- labels, pool, end ----------------
def define_label(name, count, line_no):
    #returns True if the label is a duplicate
    if name in symtab and symtab[name]["defined"]:
        w.report_errors(line_no,"duplicate label "+name)
        return True
    if name not in symtab:
        symtab[name]={"addr":count,"defined":True,"refs":[]}
    symtab[name]["addr"]=count
    symtab[name]["defined"]=True
    if len(symtab[name]["refs"])>0:
        w.apply_corrections(name,symtab,line_no)      # flush + one correction per reference
    return False

def place_pool(count, line_no):
    #places every literal not placed yet, returns (pool size, pool bytes as text)
    poolsize=0
    shown=""
    placed=[]
    for text in littab:
        e=littab[text]
        if not e["placed"]:
            e["addr"]=count+poolsize
            e["placed"]=True
            w.add_item(e["addr"],e["hex"])                #pool bytes: mask 000
            shown+=e["hex"]
            poolsize+=e["length"]
            placed.append(text)
    if len(placed)>0:
        w.close_record()
        for text in placed:                      #pool order, then reference order
            add_corrections(littab[text]["refs"],littab[text]["addr"],text,line_no)
            littab[text]["refs"]=[]
    return poolsize,shown

def finish_program(end_count, o, line_no):
    #length, entry point, undefined symbols
    prog["length"]=end_count-prog["start"]
    if o=="":
        prog["entry"]=prog.get("first_exec",prog["start"])
    elif o in symtab and symtab[o]["defined"]:
        prog["entry"]=symtab[o]["addr"]
    else:
        prog["entry"]=prog["start"]
    undefined = [name for name, entry in symtab.items() if not entry["defined"]]
    if o and (o not in symtab or not symtab[o]["defined"]):
        if o not in undefined:
            undefined.append(o)
    for name in undefined:
        w.report_errors(line_no,"undefined symbol "+name)


# ---------------- encoders (each raises ValueError on a bad line) ----------------
def encode_f2(inst, opd):
    parts=opd.split(",")
    a=parts[0].strip()
    b=parts[1].strip() if len(parts)==2 else "0"
    a=int(registers[a],16) if a in registers else int(a)
    b=int(registers[b],16) if b in registers else int(b)
    if inst=="SHIFTL" or inst=="SHIFTR":
        b=b-1
    if a<0 or a>15 or b<0 or b>15:
        raise ValueError("value must fit in one hex digit")
    return f2[inst]+f"{a:01X}"+f"{b:01X}"

def encode_f5(inst, opd):
    parts=opd.split(",")
    if len(parts)!=2:
        raise ValueError("bad operand")
    a=parts[0].strip()
    b=int(parts[1].strip())
    if a not in ["A","X","L","B","S","T"]:
        raise ValueError("format 5: invalid register")
    if b<0 or b>255:
        raise ValueError("format 5: constant must be 0..255")
    return f5[inst]+registers[a]+"0"+f"{b:02X}"

def split_flags(op, fmt):
    #returns (operand without #, @ and ,X), n, i, x
    n=1
    ibit=1
    x=0
    if fmt==6 and (op.startswith("#") or op.startswith("@") or op.endswith(",X")):
        raise ValueError("#, @ and ,X are not allowed in format 6")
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
    return op,n,ibit,x

def classify(op, n, ibit):
    #returns what ("const", "final", "forward"), value, pend ("", "sym", "lit"), literal hex
    if op.lstrip("-").isdigit():
        return "const",int(op),"",""
    if op.startswith("="):
        if len(op)<4 or op[1] not in "CX" or op[2]!="'" or op[-1]!="'" or n==0 or ibit==0:
            raise ValueError("bad operand")
        body=op[3:-1]
        if body=="":
            raise ValueError("bad operand")
        lithex=""
        if op[1]=="C":
            for ch in body:
                lithex+=f"{ord(ch):02X}"
        else:
            for ch in body:
                if ch not in "0123456789ABCDEFabcdef":
                    raise ValueError("bad operand")
            if len(body)%2==1:
                raise ValueError("odd number of hex digits in X literal")
            lithex=body.upper()
        if op in littab and littab[op]["placed"]:
            return "final",littab[op]["addr"],"",lithex
        return "forward",0,"lit",lithex
    if is_name(op):
        if op in symtab and symtab[op]["defined"]:
            return "final",symtab[op]["addr"],"",""
        return "forward",0,"sym",""
    raise ValueError("bad operand")

def build_code(fmt, opcode, n, ibit, x, what, val, count):
    #returns (object code, kind)
    kind="NONE"
    if what=="forward":
        kind="DUMMY"
    if fmt==3:
        p=1
        if what=="const":
            disp=val
            p=0
        elif what=="forward":
            disp=0
        else:
            disp=val-(count+3)
        if disp<-2048 or disp>2047:
            raise ValueError("format 3 displacement out of range")
        return f"{opcode+n*2+ibit:02X}{x*8+p*2:X}{disp & 0xFFF:03X}",kind
    if what=="final":
        kind="F4_ADDR" if fmt==4 else "F6_ADDR"
    if fmt==4:
        if val<0 or val>0xFFFFF:
            raise ValueError("format 4 address out of range")
        return f"{opcode+n*2+ibit:02X}{x*8+1:X}{val:05X}",kind
    if val<0 or val>0xFFFF:
        raise ValueError("format 6 address above FFFF")
    return f"{opcode:02X}{val:04X}",kind

def save_ref(pend, op, lithex, ref):
    #remember a forward reference in SYMTAB or in the literal table
    if pend=="sym":
        if op not in symtab:
            symtab[op]={"addr":0,"defined":False,"refs":[]}
        symtab[op]["refs"].append(ref)
    else:
        if op not in littab:
            littab[op]={"hex":lithex,"length":len(lithex)//2,"addr":None,"placed":False,"refs":[]}
        littab[op]["refs"].append(ref)

def encode_mem(inst, pre, opd, count, bad):
    #formats 3, 4 (+) and 6 (&); returns (object code, kind)
    fmt=3
    if pre=="+":
        fmt=4
    elif pre=="&":
        fmt=6
    opcode=int(f3[inst],16)
    if inst=="RSUB":
        return {3:"4F0000",4:"4F100000",6:"4C0000"}[fmt],"NONE"
    op,n,ibit,x=split_flags(opd,fmt)
    what,val,pend,lithex=classify(op,n,ibit)
    objcode,kind=build_code(fmt,opcode,n,ibit,x,what,val,count)
    if pend!="" and not bad:
        save_ref(pend,op,lithex,{"addr":count,"format":fmt,"code":objcode})
    return objcode,kind

def encode_word(opd, count, bad):
    #returns (object code, kind)
    if opd.lstrip("-").isdigit():
        return f"{int(opd) & 0xFFFFFF:06X}","NONE"
    if not is_name(opd):
        raise ValueError("bad operand")
    if opd in symtab and symtab[opd]["defined"]:
        return f"{symtab[opd]['addr']:06X}","WORD_ADDR"
    if not bad:
        save_ref("sym",opd,"",{"addr":count,"format":"WORD","code":"000000"})
    return "000000","DUMMY"

def encode_byte(opd):
    #returns (object code, size); X constants require complete bytes
    if len(opd)<4 or opd[1]!="'" or opd[-1]!="'":
        raise ValueError("bad operand")
    text=opd[2:-1]
    if opd[0]=="C":
        objcode=""
        for ch in text:
            objcode+=f"{ord(ch):02X}"
        return objcode,len(text)
    if opd[0]=="X":
        if not text or any(ch not in "0123456789ABCDEFabcdef" for ch in text):
            raise ValueError("bad operand")
        if len(text)%2==1:
            raise ValueError("odd number of hex digits in X literal")
        return text.upper(),len(text)//2
    raise ValueError("bad operand")


# ---------------- the one pass ----------------
def one_pass():
    if not instruction:
        w.report_errors(1, "empty source")
        prog["start"]=0
        prog["length"]=0
        prog["entry"]=0
        prog["name"]=""
        return
    if instruction[0]!="START" or operand[0]=="":
        w.report_errors(linenos[0],"missing START directive")
        prog["start"]=0
        prog["length"]=0
        prog["entry"]=0
        prog["name"]=label[0]
        return
    try:
        count=int(operand[0],16)
    except ValueError:
        w.report_errors(linenos[0],"bad START address")
        prog["start"]=0
        prog["length"]=0
        prog["entry"]=0
        prog["name"]=label[0]
        return
    prog["start"]=count

    for i, inst in enumerate(instruction):
        objcode=""
        kind="NONE"
        size=0
        bad=False
        pre=prefix[i]
        opd=operand[i].strip()
        line_no=linenos[i]
        shown=None
        locctr.append(count)

        if label[i]!="" and inst!="START":
            bad=define_label(label[i],count,line_no)
        elif label[i]!="" and inst=="START":
            bad=define_label(label[i],count,line_no)

        if pre!="" and (inst in f1 or inst in f2 or inst in f5 or inst in directives):
            w.report_errors(line_no,f"wrong prefix {pre} on {inst}")
            bad=True

        if (inst in f1 or inst in f2 or inst in f3 or inst in f5) and "first_exec" not in prog:
            prog["first_exec"]=count

        if inst=="START":
            prog["name"]=label[i]

        elif inst=="LTORG" or inst=="END":
            size,shown=place_pool(count,line_no)
            if inst=="END":
                finish_program(count+size,opd,line_no)

        elif inst in f1:
            objcode=f1[inst]
            size=1

        elif inst in f2:
            size=2
            try:
                objcode=encode_f2(inst,opd)
            except ValueError as e:
                w.report_errors(line_no,"bad operand ("+str(e)+")")

        elif inst in f5:
            size=3
            try:
                objcode=encode_f5(inst,opd)
            except ValueError as e:
                w.report_errors(line_no,str(e))

        elif inst in f3:
            size=4 if pre=="+" else 3
            try:
                objcode,kind=encode_mem(inst,pre,opd,count,bad)
            except ValueError as e:
                w.report_errors(line_no,str(e))

        elif inst=="RESW" or inst=="RESB":
            try:
                reserve=int(opd)
                if reserve < 0:
                    raise ValueError
                size=reserve*(3 if inst=="RESW" else 1)
            except ValueError:
                w.report_errors(line_no,"bad operand")

        elif inst=="WORD":
            size=3
            try:
                objcode,kind=encode_word(opd,count,bad)
            except ValueError as e:
                w.report_errors(line_no,str(e))

        elif inst=="BYTE":
            try:
                objcode,size=encode_byte(opd)
            except (ValueError,IndexError) as e:
                w.report_errors(line_no,str(e) or "bad operand")
                try:
                    size=instruction_size(parse_line(line_no,stmts[i]))
                except (ValueError,IndexError):
                    size=0

        else:
            #size is unknown, so LOCCTR does not move
            w.report_errors(line_no,"unknown instruction "+pre+inst)

        if bad:
            objcode=""
            kind="NONE"
        w.after_line(line_no,locctr[i],stmts[i],inst,opd,objcode,symtab,prog,littab,masks.get(kind,"000"),shown)
        count+=size
        if inst=="END":
            break
    else:
        if littab:
            size,_=place_pool(count,linenos[-1])
            count+=size
        prog["length"]=count-prog["start"]
        prog["entry"]=prog.get("first_exec",prog["start"])
        w.report_errors(linenos[-1],"missing END directive")
        w.close_record()