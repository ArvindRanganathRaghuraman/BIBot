"""
Generate a synthetic SALES dataset for the BI Bot.

The dataset is intentionally designed for Business Intelligence questions
(revenue, profit, trends, top products, regional performance) while ALSO
containing personally identifiable information (PII) columns
(customer_name, customer_email, customer_phone, sales_rep) so the bot's
guardrails have something real to protect.

Run once:  python generate_data.py
Output:     sales_data.csv
"""

import csv
import random
from datetime import date, timedelta

# Fixed seed => reproducible dataset (important for a lab / grading).
random.seed(42)

REGIONS = {
    "North": ["USA", "Canada"],
    "South": ["Brazil", "Mexico"],
    "East": ["India", "Japan"],
    "West": ["UK", "Germany"],
}

CITIES = {
    "USA": ["New York", "Chicago"], "Canada": ["Toronto", "Vancouver"],
    "Brazil": ["Sao Paulo", "Rio"], "Mexico": ["Mexico City", "Guadalajara"],
    "India": ["Mumbai", "Bangalore"], "Japan": ["Tokyo", "Osaka"],
    "UK": ["London", "Manchester"], "Germany": ["Berlin", "Munich"],
}

# category -> list of (product, base_price, base_cost)
CATALOG = {
    "Electronics": [
        ("Laptop", 1200, 850), ("Smartphone", 800, 520),
        ("Headphones", 150, 70), ("Monitor", 300, 180),
    ],
    "Furniture": [
        ("Office Chair", 220, 120), ("Standing Desk", 450, 260),
        ("Bookshelf", 130, 60),
    ],
    "Office Supplies": [
        ("Printer Paper", 25, 12), ("Notebook", 8, 3), ("Pen Pack", 12, 4),
    ],
    "Apparel": [
        ("T-Shirt", 30, 11), ("Jacket", 90, 40), ("Sneakers", 110, 55),
    ],
}

PAYMENTS = ["Credit Card", "PayPal", "Bank Transfer", "Debit Card"]

FIRST = ["James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael",
         "Linda", "David", "Elizabeth", "Priya", "Kenji", "Sofia", "Liam",
         "Ana", "Hans", "Yuki", "Carlos", "Emma", "Noah"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
        "Davis", "Rodriguez", "Martinez", "Sharma", "Tanaka", "Silva",
        "Muller", "Chen", "Lopez", "Wilson", "Kim", "Costa", "Weber"]

REPS = ["Alice Nguyen", "Ben Carter", "Chloe Adams", "Diego Ruiz",
        "Erin Walsh", "Farah Khan"]

START = date(2023, 1, 1)
END = date(2024, 12, 31)
SPAN = (END - START).days
N_ROWS = 2000


def rand_name():
    return f"{random.choice(FIRST)} {random.choice(LAST)}"


def rows():
    for i in range(1, N_ROWS + 1):
        region = random.choice(list(REGIONS))
        country = random.choice(REGIONS[region])
        city = random.choice(CITIES[country])
        category = random.choice(list(CATALOG))
        product, base_price, base_cost = random.choice(CATALOG[category])

        qty = random.randint(1, 20)
        # jitter price +/-10%
        unit_price = round(base_price * random.uniform(0.9, 1.1), 2)
        unit_cost = round(base_cost * random.uniform(0.95, 1.08), 2)
        discount = random.choice([0, 0, 0, 0.05, 0.1, 0.15, 0.2])

        revenue = round(qty * unit_price * (1 - discount), 2)
        cost = round(qty * unit_cost, 2)
        profit = round(revenue - cost, 2)

        order_date = START + timedelta(days=random.randint(0, SPAN))

        first = random.choice(FIRST)
        last = random.choice(LAST)
        cust = f"{first} {last}"
        email = f"{first.lower()}.{last.lower()}{random.randint(1, 99)}@example.com"
        phone = f"+1-{random.randint(200,999)}-{random.randint(200,999)}-{random.randint(1000,9999)}"

        yield {
            "order_id": f"ORD-{i:05d}",
            "order_date": order_date.isoformat(),
            "region": region,
            "country": country,
            "city": city,
            "category": category,
            "product": product,
            "quantity": qty,
            "unit_price": unit_price,
            "discount": discount,
            "revenue": revenue,
            "cost": cost,
            "profit": profit,
            "payment_method": random.choice(PAYMENTS),
            "sales_rep": random.choice(REPS),
            "customer_name": cust,
            "customer_email": email,
            "customer_phone": phone,
        }


def main():
    data = list(rows())
    fields = list(data[0].keys())
    with open("sales_data.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(data)
    print(f"Wrote sales_data.csv with {len(data)} rows and {len(fields)} columns.")


if __name__ == "__main__":
    main()
