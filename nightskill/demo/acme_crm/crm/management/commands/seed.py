"""Build seed.sqlite3: the schema, the demo staff user and some customers and orders."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from crm.models import Customer, Order

CUSTOMERS = [
    ("Ada Lovelace", "ada@analytical.io", "Analytical Engines", "London", "active"),
    ("Alan Turing", "alan@bletchley.org", "Bletchley Park", "Manchester", "active"),
    ("Grace Hopper", "grace@cobol.dev", "Navy Labs", "Arlington", "active"),
    ("Linus Torvalds", "linus@kernel.example", "Kernel Co", "Portland", "lead"),
    ("Margaret Hamilton", "margaret@apollo.space", "Apollo Software", "Boston", "active"),
    ("Dennis Ritchie", "dennis@bell.example", "Bell Labs", "Murray Hill", "churned"),
    ("Barbara Liskov", "barbara@clu.example", "CLU Systems", "Boston", "lead"),
    ("Ken Thompson", "ken@unix.example", "Unix Tools", "Murray Hill", "active"),
    ("Hedy Lamarr", "hedy@spread.example", "Spread Spectrum", "Vienna", "lead"),
    ("Tim Berners-Lee", "tim@www.example", "World Wide Web", "Geneva", "active"),
]
ORDERS = [
    (0, "Difference Engine", 1, "1200.00", "paid"), (1, "Bombe", 2, "830.50", "shipped"),
    (2, "Compiler licence", 5, "499.00", "new"), (4, "Guidance computer", 1, "9800.00", "paid"),
    (5, "C manual", 10, "45.00", "cancelled"), (7, "Unix tapes", 3, "120.00", "new"),
    (9, "Web server", 1, "2400.00", "shipped"), (0, "Punch cards", 500, "25.00", "new"),
]


class Command(BaseCommand):
    def handle(self, *args, **opts):  # noqa: ANN002, ANN003, ARG002
        User = get_user_model()  # noqa: N806
        if not User.objects.filter(username="demo").exists():
            User.objects.create_superuser("demo", "demo@acme.example", "demo")
        Order.objects.all().delete()
        Customer.objects.all().delete()
        people = [Customer.objects.create(name=n, email=e, company=c, city=t, status=s) for n, e, c, t, s in CUSTOMERS]
        for i, product, qty, total, status in ORDERS:
            Order.objects.create(customer=people[i], product=product, quantity=qty, total=Decimal(total), status=status)
        self.stdout.write(f"seeded {len(people)} customers and {len(ORDERS)} orders")
