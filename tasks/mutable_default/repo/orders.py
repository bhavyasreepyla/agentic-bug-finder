class Order:
    """A customer order: a list of (sku, qty) items."""

    # BUG: mutable default argument — the SAME list object is shared by every
    # Order constructed without an explicit items argument.
    def __init__(self, customer, items=[]):
        self.customer = customer
        self.items = items

    def add_item(self, sku, qty=1):
        self.items.append((sku, qty))

    def total_quantity(self):
        return sum(qty for _, qty in self.items)
