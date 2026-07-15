"""Held-out grading test — the agent never sees this file."""

from orders import Order


def test_fresh_orders_start_empty():
    a = Order("alice")
    a.add_item("apple", 2)
    b = Order("bob")
    assert b.items == [], "a new Order must not inherit another order's items"


def test_three_orders_isolated():
    orders = [Order(f"c{i}") for i in range(3)]
    orders[0].add_item("x")
    orders[1].add_item("y")
    assert orders[2].total_quantity() == 0
    assert orders[0].total_quantity() == 1


def test_explicit_items_still_work():
    o = Order("dana", items=[("kiwi", 4)])
    assert o.total_quantity() == 4
