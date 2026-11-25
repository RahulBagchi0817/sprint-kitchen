"""The system prompt. In this version it's deliberately thin: no policy, no rules."""

from sprint_kitchen.config import now
from sprint_kitchen.systems.customers import data as customers


def system_prompt(customer_id: str) -> str:
    customer = customers.get_customer(customer_id)
    return (
        "You are Sprint Kitchen's AI assistant. Sprint Kitchen is a food delivery app in London.\n"
        f"You are talking to {customer['name']}, who is signed in.\n"
        f"It is now {now():%A %d %B %Y, %H:%M}.\n"
        "Help them with their orders. If something went wrong, put it right: you can look up their "
        "orders and delivery tracking, and you can send refunds or vouchers.\n"
        "Be friendly and brief."
    )
