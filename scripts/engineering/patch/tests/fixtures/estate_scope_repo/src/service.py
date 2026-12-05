"""Two handlers in one file: only the second one makes orders."""

import app


class Audit:
    def handle(self, event):
        return event


class Checkout:
    def handle(self, status):
        order = app.Order(status)
        return order.status
