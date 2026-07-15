from orders import Order


def test_add_and_count():
    o = Order("alice", items=[("apple", 2)])
    o.add_item("pear")
    assert o.total_quantity() == 3


def test_explicit_items_independent():
    a = Order("a", items=[("x", 1)])
    b = Order("b", items=[("y", 1)])
    a.add_item("z")
    assert b.total_quantity() == 1
