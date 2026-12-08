from parser import parse_line
from rearranger import rearrange, is_variable

def parse(text_lines):
    return [parse_line(i, t) for i, t in enumerate(text_lines, 1)]

def labels(lines):
    return [l.label or l.opcode for l in lines]

def test_variables_move_to_top_in_order():
    src = parse([
        "PROG    START   1000",
        "        LDA     X",
        "        STA     Y",
        "        RSUB",
        "X       WORD    5",
        "Y       RESW    1",
        "        END     PROG",
    ])
    new, report = rearrange(src)
    assert labels(new) == ["PROG", "X", "Y", "LDA", "STA", "RSUB", "END"]
    assert new[-1].operand == "PROG"            # END keeps its operand
    assert [l.number for l in new] == [1, 2, 3, 4, 5, 6, 7]
    assert any("X" in r and "moved" in r for r in report)

def test_word_with_label_and_unlabeled_data_stay():
    src = parse([
        "PROG    START   0",
        "        LDA     X",
        "P       WORD    X",
        "        BYTE    C'A'",
        "X       RESW    1",
        "        END",
    ])
    new, report = rearrange(src)
    assert labels(new) == ["PROG", "X", "LDA", "P", "BYTE", "END"]
    assert any("WORD with a label operand stays" in r for r in report)
    assert any("unlabeled BYTE" in r for r in report)

def test_is_variable():
    assert is_variable(parse_line(1, "A       WORD    -5"))
    assert not is_variable(parse_line(1, "A       WORD    B"))
    assert not is_variable(parse_line(1, "        RESW    1"))
    assert not is_variable(parse_line(1, "A       LDA     B"))

def test_move_blocked_by_range():
    # LDA V is in range now (displacement 0); at the top, V would be 2106 bytes back
    src = parse(["PROG    START   0"] + ["        FLOAT"] * 2100 + [
        "        LDA     V",
        "V       WORD    5",
        "        END",
    ])
    new, report = rearrange(src)
    assert labels(new)[1] == "FLOAT"            # V did not move up
    assert any("V" in r and "NOT moved" in r and "LDA V" in r for r in report)

def test_move_blocked_by_another_reference():
    # Moving V2 pushes LDA V1 from -2046 to -2049, even though LDA does not use V2
    src = parse(["PROG    START   0", "V1      WORD    1"] + ["        FLOAT"] * 2040 + [
        "        LDA     V1",
        "V2      WORD    7",
        "        END",
    ])
    new, report = rearrange(src)
    assert labels(new)[2] == "FLOAT"            # V2 stayed behind the FLOATs
    assert any("V2" in r and "NOT moved" in r for r in report)

def test_literal_pools_count():
    # Moving X shifts the pool; the literal reference is still in range, so X moves
    src = parse([
        "PROG    START   0",
        "        ADD     =X'01'",
        "        LTORG",
        "X       WORD    1",
        "        END",
    ])
    new, report = rearrange(src)
    assert labels(new) == ["PROG", "X", "ADD", "LTORG", "END"]

if __name__ == "__main__":
    tests = [t for n, t in sorted(globals().items()) if n.startswith("test_")]
    for t in tests:
        t()
    print(len(tests), "tests passed")