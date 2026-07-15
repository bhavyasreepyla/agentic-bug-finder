class Order:
    """A customer order: a list of (sku, qty) items."""

    def __init__(self, customer, items=None):
        self.customer = customer
        self.items = list(items) if items is not None else []

    def add_item(self, sku, qty=1):
        self.items.append((sku, qty))

    def total_quantity(self):
        return sum(qty for _, qty in self.items)
