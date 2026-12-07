from dataclasses import dataclass, field

@dataclass
class Literal:   
    text: str                   
    length: int                
    data: str                  
    address: int = None        
    placed: bool = False
    refs: list = field(default_factory=list)   

def literal_bytes(text):
    kind = text[1:2]
    body = text[3:-1]
    if text[2:3] != "'" or text[-1] != "'" or kind not in ("C", "X"):
        raise ValueError("bad literal")
    if kind == "C":
        return len(body), body.encode("ascii").hex().upper()
    if len(body) % 2 == 1:
        raise ValueError("odd number of hex digits")
    int(body, 16)              
    return len(body) // 2, body.upper()

class LiteralTable:
    def __init__(self):
        self.entries = {}      

    def use(self, text, ref=None):
        if text not in self.entries:
            length, data = literal_bytes(text)
            self.entries[text] = Literal(text, length, data)
        entry = self.entries[text]
        if entry.placed:
            return entry, True          
        entry.refs.append(ref)
        return entry, False             

    def place_pool(self, locctr):
        pool = []
        for entry in self.entries.values():
            if not entry.placed:
                entry.address = locctr
                entry.placed = True
                locctr += entry.length
                pool.append(entry)
        return locctr, pool