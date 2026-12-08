from parser import parse_line, instruction_size

def test_comment():
    line = parse_line(1, "LOOP    +LDA    LENGTH  load the length")
    assert line.label == "LOOP"
    assert line.prefix == "+"
    assert line.opcode == "LDA"
    assert line.operand == "LENGTH"
    assert line.comment == "load the length"
    assert instruction_size(line) == 4

def test_prefix_on_format2():
    line = parse_line(2, "        +CLEAR  X")
    assert line.prefix == "+"
    assert instruction_size(line) == 2

def test_resb():
    line = parse_line(3, "BUF     RESB    10")
    assert instruction_size(line) == 10

def test_blank_line():
    line = parse_line(4, "")
    assert line.label == ""
    assert line.opcode == ""
    assert instruction_size(line) == 0

def test_float_no_operand():
    line = parse_line(5, "        FLOAT")
    assert line.operand == ""
    assert instruction_size(line) == 1

def test_format6():
    line = parse_line(6, "        &LDA    RESULT")
    assert line.prefix == "&"
    assert instruction_size(line) == 3

def test_byte_hex():
    line = parse_line(7, "MSG     BYTE    X'0A'")
    assert instruction_size(line) == 1

def test_byte_chars():
    line = parse_line(8, "MSG     BYTE    C'EOF'")
    assert instruction_size(line) == 3

def test_format5():
    line = parse_line(9, "        ADDK    X,5")
    assert line.prefix == ""
    assert line.operand == "X,5"
    assert instruction_size(line) == 3

def test_start():
    line = parse_line(10, "TESTFW  START   0")
    assert line.label == "TESTFW"
    assert line.opcode == "START"
    assert instruction_size(line) == 0

if __name__ == "__main__":
    tests = [t for name, t in sorted(globals().items()) if name.startswith("test_")]
    for t in tests:
        t()
    print(len(tests), "tests passed")