MAX_BYTES = 0x1E        # 30 bytes max per T record
t_records = []          # closed T records, in the order produced
open_start = None       # start address of the open record
open_code = ""          # object code collected so far (hex string)
errors=[]            # list of error messages
def Hrecord(program_name, start_address, program_length):
    return f"H^{program_name.ljust(6)}^{start_address:06X}^{program_length:06X}"

def Trecord(start_address, object_code, mask):
    return f"T^{start_address:06X}^{len(object_code)//2:02X}^{mask}^{object_code}"
def Erecord(start_address):
    return f"E^{start_address:06X}"

def close_record(mask='000'):
    global open_start, open_code
    if open_code != "":                        # only if something is open
        t_records.append(Trecord(open_start, open_code, mask))
    open_start = None
    open_code = ""

def add_item(address, object_code, mask='000'):
    global open_start, open_code
    if open_code != "" and (len(open_code) + len(object_code)) // 2 > MAX_BYTES:
        close_record()                         # rule: record would be too long
    if open_code == "":
        open_start = address                   # new record starts at this item
    open_code += object_code
    if mask != '000':                          # rule: item with a final address
        close_record(mask)

def add_correction(address, object_code, mask='000'):
    close_record()                             # rule: close before corrections
    t_records.append(Trecord(address, object_code, mask))

def report_errors(line_no, msg):
    text=f"Error line {line_no}: {msg}"
    print(text)
    errors.append(text)
with open("TESTFW.txt") as f:
    for line in f:
        words = line.split()
        if len(words) >= 3 and words[1] == 'START':
            program_name = words[0]
            start_address = int(words[2], 16)
            break
            

print(Hrecord(program_name, start_address, 0))
print(Trecord(start_address=0, object_code='141033', mask='000'))
print(Erecord(start_address=0))
report_errors(8, "undefined symbol DONE")
report_errors(14, "format 5 constant out of range")
print(errors)
add_item(0x1003, '010005')
add_item(0x1006, '0F100000')
add_item(0x100A, '0F101000', '01F')
print(t_records[0])   # T^001003^0B^01F^0100050F1000000F101000