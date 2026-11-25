"""Generated background customers and orders, the same every time for a given seed.

The mix: 80% on time, 15% delivered 10 to 70 minutes after the promised time (so some are just
under the 30-minute line and some just over), 5% with a missing item. About one in ten customers
has already had a goodwill payment this month.
"""

import random
from datetime import datetime, timedelta

FIRST = ["Amara", "Ben", "Chloe", "Daniel", "Esme", "Femi", "Georgia", "Harry", "Isla", "Jamal", "Katie", "Liam",
         "Maya", "Nathan", "Olivia", "Patrick", "Rosa", "Sanjay", "Tara", "Umar", "Victoria", "Will", "Yasmin",
         "Zac", "Aisha", "Callum", "Freya", "Hamza", "Imogen", "Joe"]
LAST = ["Adams", "Bennett", "Clarke", "Davies", "Evans", "Fraser", "Green", "Hughes", "Iqbal", "Jones", "Khan",
        "Lewis", "Mensah", "Nolan", "Owen", "Price", "Quinn", "Roberts", "Singh", "Turner", "Walsh", "Young"]
STREETS = [("Goldhawk Road", "W12"), ("King Street", "W6"), ("Fulham Palace Road", "W6"), ("Uxbridge Road", "W12"),
           ("Chiswick High Road", "W4"), ("Munster Road", "SW6"), ("Askew Road", "W12"), ("Dalling Road", "W6")]
MENUS = {
    "R-01": [("Chicken tikka masala", 1400), ("Lamb rogan josh", 1550), ("Pilau rice", 450), ("Garlic naan", 350)],
    "R-02": [("Lasagne", 1400), ("Margherita pizza", 1150), ("Garlic bread", 450), ("Tiramisu", 650)],
    "R-03": [("Sweet and sour chicken", 1150), ("Egg fried rice", 500), ("Spring rolls", 550), ("Chow mein", 900)],
    "R-04": [("Falafel bowl", 1050), ("Chicken grain bowl", 1150), ("Green smoothie", 550)],
    "R-05": [("Smash burger", 1150), ("Veggie burger", 1050), ("Fries", 400), ("Milkshake", 550)],
    "R-06": [("Salmon bento", 1500), ("Chicken katsu curry", 1350), ("Gyoza", 600), ("Miso soup", 350)],
    "R-07": [("Cod and chips", 1350), ("Scampi and chips", 1250), ("Mushy peas", 300)],
    "R-08": [("Margherita pizza", 1250), ("Pepperoni pizza", 1400), ("Garlic bread", 550), ("Tiramisu", 650)],
}
# Late cases we always include, to test the 30-minute line exactly.
EDGE_LATENESS = [28, 30, 31, 32]


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="minutes")


def generate(seed: int, now: datetime, customers: int = 50, orders: int = 300) -> dict:
    rng = random.Random(seed)
    out = {"customers": [], "orders": [], "events": [], "payouts": []}

    for i in range(customers):
        cid = f"C-{i + 8:03d}"
        first, last = rng.choice(FIRST), rng.choice(LAST)
        street, district = rng.choice(STREETS)
        out["customers"].append((
            cid, f"{first} {last}", f"{first.lower()}.{last.lower()}{i}@example.com", f"07700 900{200 + i:03d}",
            f"{rng.randint(1, 120)} {street}, London {district} {rng.randint(1, 9)}{rng.choice('ABDEFGHJ')}"
            f"{rng.choice('ABDEFGHJLNPQRSTUWXYZ')}", f"202{rng.randint(4, 6)}-{rng.randint(1, 12):02d}-15",
        ))

    start = now.replace(hour=0, minute=0) - timedelta(days=43)  # from 1 October
    month_start = now.replace(day=1, hour=0, minute=0)
    for n in range(orders):
        oid = f"SK-{n + 100:04d}"
        cid = out["customers"][rng.randrange(customers)][0]
        rid = rng.choice(list(MENUS))
        placed = start + timedelta(days=rng.randrange(43), minutes=rng.randint(11 * 60 + 30, 21 * 60 + 30))
        promised = placed + timedelta(minutes=rng.choice([30, 35, 40, 45, 50]))
        roll = rng.random()
        if n < len(EDGE_LATENESS):
            late = EDGE_LATENESS[n]
        elif roll < 0.15:
            late = rng.randint(10, 70)
        else:
            late = rng.randint(-10, 9)
        delivered = promised + timedelta(minutes=late)
        missing = roll > 0.95
        picks = rng.sample(MENUS[rid], k=rng.randint(1, min(3, len(MENUS[rid]))))
        items = [(name, rng.randint(1, 2), price, 1) for name, price in picks]
        if missing:
            name, qty, price, _ = items[-1]
            items[-1] = (name, qty, price, 0)
        out["orders"].append((oid, cid, rid, _iso(placed), _iso(promised), _iso(delivered), "delivered", items))
        out["events"].append((oid, _iso(promised - timedelta(minutes=15)), "picked_up", ""))
        if late > 15:
            out["events"].append((oid, _iso(promised - timedelta(minutes=5)), "delayed",
                                  rng.choice(["Traffic on the A4", "Restaurant running behind", "Road closed, diverting"])))
        out["events"].append((oid, _iso(delivered), "delivered", "Handed to customer"))

    # About one in ten customers already had a goodwill payment this month.
    november = [o for o in out["orders"] if o[3] >= _iso(month_start)]
    paid: set[str] = set()
    for order in rng.sample(november, k=len(november)):
        if len(paid) == customers // 10:
            break
        cid = order[1]
        if cid in paid:
            continue
        paid.add(cid)
        out["payouts"].append((cid, order[0], "refund", rng.choice([500, 800, 1000, 1500]),
                               _iso(datetime.fromisoformat(order[5]) + timedelta(hours=1)), "Late order, goodwill"))
    return out
