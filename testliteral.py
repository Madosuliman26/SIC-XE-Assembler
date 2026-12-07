from literal import LiteralTable,literal_bytes 

def test_bytes():
    assert literal_bytes("=C'EOF'") == (3, "454F46")
    assert literal_bytes("=X'0A'") == (1, "0A")

def test_odd_hex_is_error():
    try:
        literal_bytes("=X'0A1'")
        assert False
    except ValueError:
        pass

def test_duplicates_merge():
    t = LiteralTable()
    t.use("=X'01'", 10)
    t.use("=X'01'", 20)
    assert len(t.entries) == 1
    assert t.entries["=X'01'"].refs == [10, 20]

def test_pool_order_and_addresses():
    t = LiteralTable()
    t.use("=C'EOF'", 1)
    t.use("=X'01'", 2)
    t.use("=C'EOF'", 3)
    end, pool = t.place_pool(100)
    assert [p.text for p in pool] == ["=C'EOF'", "=X'01'"]
    assert pool[0].address == 100 and pool[1].address == 103
    assert end == 104

def test_backward_reference():
    t = LiteralTable()
    t.use("=X'01'", 1)
    t.place_pool(50)
    entry, backward = t.use("=X'01'", 2)
    assert backward and entry.address == 50

if __name__ == "__main__":
    tests = [t for n, t in sorted(globals().items()) if n.startswith("test_")]
    for t in tests:
        t()
    print(len(tests), "tests passed")