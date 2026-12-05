"""Order app."""


class Order:
    """An order with a status field."""

    def __init__(self, status):
        self.status = status

    def is_open(self):
        return self.status == "open"
