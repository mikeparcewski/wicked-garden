"""Views over orders."""

from app import Order


class OrderView:
    def render(self, order: Order) -> str:
        return "status=" + order.status


def show(order):
    return OrderView().render(order)
