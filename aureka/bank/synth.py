"""A synthetic stand-in for the organisers' Excel, for development and for the tests.

It is NOT the organisers' data. It exists so the engine can be built and tested before their file is loaded, and
every screen that shows it says so. The shape follows the brief: 100 customers, up to three savings accounts each,
FDs, loans, debit cards mapped to accounts, credit cards, and about 1,700 transactions. The first six customers are
the demo callers from the design document; the rest are random but fixed by a seed.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from .db import LocalBank
from .money import to_paise

FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rahul", "Sneha", "Arjun", "Pooja", "Imran", "Neha", "Suresh", "Kavita",
         "Manoj", "Anjali", "Deepak", "Ritu", "Harish", "Lata", "Naveen", "Shilpa"]
LAST = ["Sharma", "Verma", "Patil", "Joshi", "Singh", "Gupta", "Reddy", "Chauhan", "Deshmukh", "Khan", "Yadav", "Nair"]
CITIES = ["Jaipur", "Pune", "Indore", "Bengaluru", "Jodhpur", "Nagpur", "Udaipur", "Kota", "Mumbai", "Ahmedabad"]
MERCHANTS = ["SWIGGY", "ZOMATO", "AMAZON PAY", "FLIPKART", "BIGBAZAAR", "IRCTC", "JIO RECHARGE", "AIRTEL", "PETROL PUMP",
             "MEDPLUS", "DMART", "ELECTRICITY BOARD", "BOOKMYSHOW", "OLA CABS"]

DEMO = [
    # cif, name, mobile, language, segment, city
    ("C1001", "Savitri Kulkarni", "9000000001", "mr", "retired teacher", "Pune"),
    ("C1002", "Ramesh Meena", "9000000002", "hi", "shop owner", "Jaipur"),
    ("C1003", "Aman Jain", "9000000003", "hi", "student", "Indore"),
    ("C1004", "Priya Nair", "9000000004", "en", "salaried", "Bengaluru"),
    ("C1005", "Sunita Devi", "9000000005", "hi", "farmer", "Kota"),
    ("C1006", "Vikram Rao", "9000000006", "en", "business owner", "Hyderabad"),
]


def _txns(rng: random.Random, bank: LocalBank, account_id: str, balance_paise: int, today: date, n: int, tag: str) -> None:
    bal = balance_paise
    d = today
    for i in range(n):
        d = d - timedelta(days=rng.randint(0, 3))
        credit = rng.random() < 0.3
        amt = to_paise(rng.choice([120, 250, 349, 499, 899, 1250, 2400, 5000, 18000]) + rng.randint(0, 99) / 100)
        if credit:
            desc = rng.choice(["SALARY CREDIT", "NEFT FROM RELATIVE", "UPI/CR/%d/FRIEND" % rng.randint(10**11, 10**12 - 1), "INTEREST CREDIT"])
        else:
            desc = "UPI/DR/%d/%s" % (rng.randint(10**11, 10**12 - 1), rng.choice(MERCHANTS))
        bank._db.execute(
            "INSERT OR REPLACE INTO transactions VALUES (?,?,?,?,?,?,?)",
            (f"{tag}-{i:03d}", account_id, d.isoformat(), amt, "CR" if credit else "DR", desc, bal),
        )
        bal = bal - amt if credit else bal + amt


def build(bank: LocalBank, today: date | None = None, seed: int = 7) -> None:
    today = today or date.today()
    rng = random.Random(seed)
    n = 0

    def acct(cif: str, suffix: int, kind: str, balance: float) -> str:
        nonlocal n
        n += 1
        aid = f"A{n:04d}"
        number = f"1{rng.randint(10**10, 10**11 - 1)}"
        bank.insert_account(aid, cif, number, kind, to_paise(balance))
        return aid

    def debit(cif: str, account_id: str, card_no: int, ctype: str = "Platinum Debit") -> str:
        cid = f"D{card_no:04d}"
        last4 = f"{rng.randint(0, 9999):04d}"
        bank._db.execute("INSERT OR REPLACE INTO debit_cards VALUES (?,?,?,?,?,?,?,?,?)", (cid, cif, account_id, last4, ctype, "ACTIVE", 1, 1, 1))
        return cid

    def credit(cif: str, card_no: int, due_in_days: int, outstanding: float = 18450.0) -> None:
        cid = f"R{card_no:04d}"
        bank._db.execute(
            "INSERT OR REPLACE INTO credit_cards VALUES (?,?,?,?,?,?,?,?,?)",
            (cid, cif, f"{rng.randint(0, 9999):04d}", "Zenith Credit Card", to_paise(150000), to_paise(outstanding),
             to_paise(round(outstanding * 0.05, 2)), (today + timedelta(days=due_in_days)).isoformat(), "ACTIVE"))

    for cif, name, mobile, lang, seg, city in DEMO:
        bank.insert_customer(cif, name, mobile, lang, seg, city)
    card_no = 0
    txn_tag = 0

    def add_txns(aid: str, bal: float, count: int) -> None:
        nonlocal txn_tag
        txn_tag += 1
        _txns(rng, bank, aid, to_paise(bal), today, count, f"T{txn_tag:04d}")

    # C1001: retired teacher: three savings accounts, a senior-citizen FD, an EMI due in two days.
    ids = [acct("C1001", i, "Savings Account", b) for i, b in enumerate([84250.50, 12980.00, 3100.75])]
    for a, b in zip(ids, [84250.50, 12980.00, 3100.75]):
        add_txns(a, b, 14)
    card_no += 1
    debit("C1001", ids[0], card_no)
    bank._db.execute("INSERT OR REPLACE INTO fixed_deposits VALUES (?,?,?,?,?,?,?,?)",
                     ("F0001", "C1001", to_paise(500000), "7.60", (today - timedelta(days=200)).isoformat(),
                      (today + timedelta(days=530)).isoformat(), to_paise(573250), "ACTIVE"))
    bank._db.execute("INSERT OR REPLACE INTO loans VALUES (?,?,?,?,?,?,?,?,?)",
                     ("L0001", "C1001", "Personal Loan", to_paise(200000), to_paise(112400), to_paise(6850),
                      (today + timedelta(days=2)).isoformat(), "11.50", "ACTIVE"))

    # C1002: shop owner: one account, a debit card and a credit card (the lost-card call).
    a = acct("C1002", 0, "Current Account", 215400.00)
    add_txns(a, 215400.00, 20)
    card_no += 1
    debit("C1002", a, card_no, "Business Debit")
    credit("C1002", 1002, 9)

    # C1003: student: one zero-balance account.
    a = acct("C1003", 0, "Savings Account", 0.00)
    add_txns(a, 0.0, 4)
    card_no += 1
    debit("C1003", a, card_no, "Classic Debit")

    # C1004: salaried: two accounts, debit and credit card, and one charge she does not recognise.
    a1 = acct("C1004", 0, "Savings Account", 156320.20)
    a2 = acct("C1004", 1, "Savings Account", 40500.00)
    add_txns(a1, 156320.20, 18)
    add_txns(a2, 40500.00, 8)
    bank._db.execute("INSERT OR REPLACE INTO transactions VALUES (?,?,?,?,?,?,?)",
                     ("TX-UNK", a1, today.isoformat(), to_paise(4999), "DR", "UPI/DR/412399800123/GLOBALSHOP ONLINE", to_paise(156320.20)))
    card_no += 1
    debit("C1004", a1, card_no)
    card_no += 1
    debit("C1004", a2, card_no)
    credit("C1004", 1004, 2)

    # C1005: farmer: one account, a subsidy credit.
    a = acct("C1005", 0, "Savings Account", 9460.00)
    add_txns(a, 9460.0, 10)
    bank._db.execute("INSERT OR REPLACE INTO transactions VALUES (?,?,?,?,?,?,?)",
                     ("TX-SUB", a, (today - timedelta(days=1)).isoformat(), to_paise(6000), "CR", "DBT KISAN SAMMAN NIDHI", to_paise(9460)))
    card_no += 1
    debit("C1005", a, card_no)

    # C1006: business owner: two accounts, a card, a loan (the ₹10,000 transfer call).
    a1 = acct("C1006", 0, "Current Account", 560000.00)
    a2 = acct("C1006", 1, "Savings Account", 70200.00)
    add_txns(a1, 560000.0, 12)
    add_txns(a2, 70200.0, 6)
    card_no += 1
    debit("C1006", a1, card_no)
    bank._db.execute("INSERT OR REPLACE INTO loans VALUES (?,?,?,?,?,?,?,?,?)",
                     ("L0002", "C1006", "Business Loan", to_paise(1500000), to_paise(1204000), to_paise(31200),
                      (today + timedelta(days=14)).isoformat(), "12.25", "ACTIVE"))

    # The other 94 customers.
    for i in range(94):
        cif = f"C2{i:03d}"
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        bank.insert_customer(cif, name, f"98{i:08d}", rng.choice(["en", "hi", "hi", "mr"]),
                             rng.choice(["salaried", "business owner", "homemaker", "senior citizen"]), rng.choice(CITIES))
        ids = [acct(cif, k, "Savings Account", round(rng.uniform(500, 400000), 2)) for k in range(rng.choice([1, 1, 2, 3]))]
        for aid in ids:
            add_txns(aid, 20000.0, rng.randint(6, 12))
            card_no += 1
            debit(cif, aid, card_no)
        if rng.random() < 0.35:
            bank._db.execute("INSERT OR REPLACE INTO fixed_deposits VALUES (?,?,?,?,?,?,?,?)",
                             (f"F2{i:03d}", cif, to_paise(rng.choice([50000, 100000, 250000])), rng.choice(["6.80", "7.25", "7.60"]),
                              (today - timedelta(days=rng.randint(30, 300))).isoformat(),
                              (today + timedelta(days=rng.randint(60, 700))).isoformat(), None, "ACTIVE"))
        if rng.random() < 0.3:
            emi = rng.choice([4200, 6850, 9100, 12500])
            bank._db.execute("INSERT OR REPLACE INTO loans VALUES (?,?,?,?,?,?,?,?,?)",
                             (f"L2{i:03d}", cif, rng.choice(["Personal Loan", "Vehicle Loan", "Home Loan"]), to_paise(emi * 36),
                              to_paise(emi * rng.randint(6, 30)), to_paise(emi), (today + timedelta(days=rng.randint(1, 28))).isoformat(),
                              "10.90", "ACTIVE"))
        if rng.random() < 0.25:
            credit(cif, 3000 + i, rng.randint(1, 25), round(rng.uniform(2000, 60000), 2))
    bank.set_meta("source", "synthetic-dev-standin")
    bank.commit()
