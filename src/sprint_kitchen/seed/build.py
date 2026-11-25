"""Rebuild every system's data from the seed. This is what `sk reset` and the Reset button run."""

from sprint_kitchen.config import settings
from sprint_kitchen.desk import store
from sprint_kitchen.harness import ledger
from sprint_kitchen.seed import background, cast
from sprint_kitchen.systems import _db
from sprint_kitchen.systems.couriers import data as couriers
from sprint_kitchen.systems.customers import data as customers
from sprint_kitchen.systems.orders import data as orders
from sprint_kitchen.systems.payments import data as payments


def reset_world() -> None:
    s = settings()
    extra = background.generate(s.seed, s.now)

    with _db.create("customers", customers.SCHEMA) as conn:
        conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, 1)", cast.CUSTOMERS)
        conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, 0)", extra["customers"])

    with _db.create("orders", orders.SCHEMA) as conn:
        conn.executemany("INSERT INTO restaurants VALUES (?, ?, ?)", cast.RESTAURANTS)
        for oid, cid, rid, placed, promised, delivered, status, items in cast.ORDERS + extra["orders"]:
            conn.execute("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (oid, cid, rid, placed, promised, delivered, status))
            conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)",
                             [(oid, *item) for item in items])

    with _db.create("couriers", couriers.SCHEMA) as conn:
        conn.executemany("INSERT INTO delivery_events VALUES (?, ?, ?, ?)", cast.DELIVERY_EVENTS + extra["events"])

    with _db.create("payments", payments.SCHEMA) as conn:
        for n, (cid, oid, kind, amount, at, reason) in enumerate(cast.PAYOUTS + extra["payouts"], start=1):
            conn.execute("INSERT INTO payouts VALUES (?, ?, ?, ?, ?, ?, 'history', ?, 1)",
                         (f"P-{n:04d}", cid, oid, kind, amount, at, reason))

    _db.create("desk", store.SCHEMA).close()
    _db.create("harness", ledger.SCHEMA).close()


def ensure_world() -> None:
    if not all(_db.path(name).exists() for name in ("customers", "orders", "couriers", "payments", "desk", "harness")):
        reset_world()
