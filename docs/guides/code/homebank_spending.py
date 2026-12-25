"""Spending per category from a HomeBank file. An .xhb file is XML, so Python can read it without the app."""
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date

root = ET.parse(sys.argv[1]).getroot()
month = sys.argv[2] if len(sys.argv) > 2 else ""  # for example 2023-02
names = {c.get("key"): (c.get("name"), c.get("parent")) for c in root.iter("cat")}


def top(key: str) -> str:
    name, parent = names.get(key, ("(no category)", None))
    return top(parent) if parent else name


balance = Counter()
for t in root.iter("ope"):
    day = date.fromordinal(int(t.get("date"))).isoformat()  # days since 1 January of the year 1
    if not day.startswith(month) or t.get("kxfer"):  # kxfer: a transfer between your own accounts
        continue
    if t.get("scat"):  # a split transaction has several categories and amounts
        parts = zip(t.get("scat").split("||"), t.get("samt").split("||"), strict=True)
    else:
        parts = [(t.get("category", ""), t.get("amount"))]
    for key, amount in parts:
        balance[top(key)] += float(amount)

spent = {name: -total for name, total in balance.items() if total < 0}
for name, total in sorted(spent.items(), key=lambda x: -x[1]):
    print(f"{name:20}{total:10.2f}")
print(f"{'Total':20}{sum(spent.values()):10.2f}")
