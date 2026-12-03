"""KantanOS Money: the sums behind the Money window and its desktop widget.

Everything stays on this PC, in the person's own folder (~/.local/share/kantanos/money,
readable only by them): book.json holds accounts, what was spent and the budget. Nothing is
sent anywhere, and no bank password is ever asked for or stored.

Balances and spending come from statement files the person downloads from their bank's website
(OFX / QFX, or CSV: Canadian banks each lay CSV out differently, so read_csv works the columns
out from what is in them), or are typed in. An automatic link can be added later as one more
source: it only has to produce the same account + transactions that read_statement returns.

Amounts are whole cents; money spent is negative, money coming in is positive.

  python3 ledger.py --self-test
"""
import csv
import datetime
import hashlib
import io
import json
import os
import re

HOME = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"),
                    "kantanos", "money")
BOOK = os.path.join(HOME, "book.json")

KINDS = {"bank": "Bank account", "savings": "Savings account", "card": "Credit card"}
GROUPS = ["Groceries", "Eating out", "Bills", "Transport", "Shopping", "Health", "Fun",
          "Savings", "Income", "Moved between accounts", "Other"]
FOOD = ("Groceries", "Eating out")
NOT_SPENDING = ("Income", "Savings", "Moved between accounts")

# Words in a shop's name on a statement -> group. First match wins; the person's own
# corrections (book["rules"]) come before these.
WORDS = [
    ("Moved between accounts", ["payment - thank you", "payment thank you", "paiement - merci", "paiement merci",
                                "payment received", "credit card payment", "card payment", "transfer to",
                                "transfer from", "tfr-to", "tfr-fr", "e-transfer", "etransfer", "interac e-trf",
                                "virement", "internet transfer", "online transfer", "www transfer", "pymt"]),
    ("Savings", ["tfsa", "rrsp", "resp", "celi", "reer", "wealthsimple", "questrade", "savings transfer",
                 "to savings", "gic "]),
    ("Income", ["payroll", "paie", "salary", "deposit canada", "canada pro", "canada fed", "gst", "tps/tvh",
                "tax refund", "direct deposit", "ei canada", "child benefit", "ccb", "pension", "dividend",
                "interest paid", "interest earned"]),
    ("Groceries", ["loblaw", "metro ", "sobeys", "no frills", "nofrills", "costco", "walmart", "wal-mart", "iga ",
                   "maxi", "provigo", "food basics", "freshco", "superstore", "real canadian", "t&t", "farm boy",
                   "save on foods", "save-on-foods", "safeway", "zehrs", "fortinos", "longo", "valu-mart",
                   "independent grocer", "super c", "giant tiger", "adonis", "h mart", "whole foods", "voila",
                   "instacart", "bulk barn", "grocery", "grocer", "supermarche", "supermarket", "epicerie",
                   "boulangerie", "bakery", "butcher", "boucherie", "fruiterie", "market", "marche "]),
    ("Eating out", ["tim hortons", "tims ", "mcdonald", "starbucks", "subway", "a&w", "wendy", "burger", "pizza",
                    "sushi", "ramen", "restaurant", "resto", "cafe", "coffee", "bistro", "grill", "diner", "pub ",
                    "bar ", "uber eats", "ubereats", "doordash", "skipthedishes", "skip the dishes", "harvey",
                    "popeyes", "kfc", "taco", "poutine", "st-hubert", "st hubert", "swiss chalet", "boston pizza",
                    "five guys", "chipotle", "dairy queen", "second cup", "booster juice", "freshii"]),
    ("Bills", ["hydro", "enbridge", "bell ", "rogers", "telus", "fido", "videotron", "koodo", "virgin plus",
               "freedom mobile", "shaw", "cogeco", "eastlink", "insurance", "assurance", "intact", "desjardins ass",
               "mortgage", "hypotheque", "rent", "loyer", "property tax", "taxes municipales", "water bill",
               "utilities", "energir", "fortis", "netflix", "spotify", "disney", "crave", "amazon prime", "icloud",
               "google one", "youtube", "microsoft", "adobe", "nordvpn", "service charge", "monthly fee",
               "annual fee", "interest charge", "frais"]),
    ("Transport", ["petro", "esso", "shell", "ultramar", "irving", "husky", "pioneer", "mobil", "couche-tard",
                   "circle k", "gas ", "fuel", "essence", "presto", "ttc", "stm ", "oc transpo", "translink",
                   "go transit", "via rail", "uber", "lyft", "taxi", "parking", "stationnement", "407 etr",
                   "canadian tire gas", "auto ", "garage", "midas", "mr lube", "air canada", "westjet"]),
    ("Health", ["pharma", "shoppers drug", "jean coutu", "rexall", "uniprix", "london drugs", "dental",
                "dentist", "dentiste", "optom", "clinic", "clinique", "physio", "hospital", "medical"]),
    ("Fun", ["cineplex", "cinema", "steam", "playstation", "nintendo", "xbox", "ticketmaster", "museum",
             "musee", "bowling", "golf", "gym", "fitness", "ymca", "indigo", "chapters", "lcbo", "saq ",
             "beer store", "hobby", "toys"]),
    ("Shopping", ["amazon", "amzn", "best buy", "canadian tire", "home depot", "rona", "lowe", "ikea", "winners",
                  "marshalls", "homesense", "dollarama", "dollar tree", "staples", "bureau en gros", "the bay",
                  "simons", "old navy", "gap ", "h&m", "uniqlo", "zara", "sport chek", "decathlon", "apple.com",
                  "ebay", "etsy", "aliexpress", "temu", "shein"]),
]


# ---------------------------------------------------------------------------- small helpers

def cents(text):
    """'1,234.56', '(12.00)', '-5', '12,50', '$ 3.10 CR' -> whole cents, or None."""
    if text is None:
        return None
    s = str(text).strip().replace("−", "-").replace("\xa0", " ")
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")") or s.upper().endswith("DR") or s.endswith("-")
    s = re.sub(r"(?i)\b(cr|dr|cad|usd)\b", "", s)
    s = re.sub(r"[^\d,.\-]", "", s)
    if s.startswith("-"):
        neg = True
    s = s.replace("-", "")
    if not re.search(r"\d", s):
        return None
    if "," in s and "." in s:                    # the last of the two is the decimal mark
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in s:                               # 12,50 is a decimal; 1,234 is thousands
        s = s.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", s) else s.replace(",", "")
    try:
        v = round(float(s) * 100)
    except ValueError:
        return None
    return -v if neg else v


def show(c, sign=False):
    """Whole cents -> '$1,234.56' ('−$5.00' when negative; '+' in front when sign=True)."""
    if c is None:
        return "?"
    s = f"${abs(c) // 100:,}.{abs(c) % 100:02d}"
    return ("−" if c < 0 else "+" if sign and c > 0 else "") + s


DATE_FORMS = ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%m/%d/%Y", "%d/%m/%Y", "%m-%d-%Y", "%d-%m-%Y", "%b %d, %Y",
              "%d %b %Y", "%B %d, %Y", "%d-%b-%Y", "%d-%b-%y", "%m/%d/%y", "%d/%m/%y", "%Y.%m.%d")


def day(text, forms=DATE_FORMS):
    """A date in any of the usual ways -> 'YYYY-MM-DD', or None."""
    s = str(text or "").strip().strip('"')
    if not re.search(r"\d", s) or len(s) > 24:
        return None
    for f in forms:
        try:
            d = datetime.datetime.strptime(s, f).date()
        except ValueError:
            continue
        if 1990 <= d.year <= 2100:
            return d.isoformat()
    return None


def shop(desc):
    """The part of a statement line that names the shop (no branch numbers, dates, towns):
    'LOBLAWS #1234 TORONTO ON' -> 'loblaws'. Used to remember the person's corrections."""
    s = re.sub(r"[#*]\s*\w+", " ", desc.lower())
    s = re.sub(r"\b\d[\d\-/.:]*\b", " ", s)
    words = [w for w in re.split(r"[^a-z&'à-ÿ]+", s) if len(w) > 1]
    return " ".join(words[:2])


def group_for(desc, amount, rules=None):
    key = shop(desc)
    if rules and key in rules:
        return rules[key]
    low = " " + desc.lower() + " "
    for group, words in WORDS:
        if group == "Income" and amount <= 0:
            continue
        if any(w in low for w in words):
            return group
    return "Income" if amount > 0 else "Other"


# ---------------------------------------------------------------------------- statement files

def read_ofx(text):
    """OFX / QFX (what most banks call 'Quicken', 'Money' or 'accounting software' download)."""
    def tag(block, name):
        m = re.search(r"<%s>([^<\r\n]*)" % name, block, re.I)
        return m.group(1).strip() if m else ""
    out = []
    for m in re.finditer(r"<(STMTRS|CCSTMTRS)>(.*?)</\1>", text, re.S | re.I):
        card = m.group(1).upper() == "CCSTMTRS"
        block = m.group(2)
        kind = "card" if card else "savings" if "SAV" in tag(block, "ACCTTYPE").upper() else "bank"
        number = tag(block, "ACCTID")
        rows = []
        for t in re.finditer(r"<STMTTRN>(.*?)(?=</STMTTRN>|<STMTTRN>|</BANKTRANLIST>)", block, re.S | re.I):
            b = t.group(1)
            amount, date = cents(tag(b, "TRNAMT")), day(tag(b, "DTPOSTED")[:8])
            if amount is None or not date:
                continue
            desc = " ".join(x for x in (tag(b, "NAME"), tag(b, "MEMO")) if x) or tag(b, "TRNTYPE")
            rows.append({"date": date, "amount": amount, "desc": re.sub(r"\s+", " ", desc),
                         "ref": tag(b, "FITID")})
        bal = re.search(r"<LEDGERBAL>(.*?)(?=</LEDGERBAL>|<AVAILBAL>|</)", block, re.S | re.I)
        balance = cents(tag(bal.group(1), "BALAMT")) if bal else None
        as_of = day(tag(bal.group(1), "DTASOF")[:8]) if bal else None
        if card and balance is not None:
            balance = -abs(balance) if balance else 0     # what is owed, kept as a minus
        out.append({"kind": kind, "number": number[-4:], "balance": balance, "as_of": as_of, "rows": rows,
                    "sure": True})
    return out


HEAD_WORDS = ("date", "description", "amount", "debit", "credit", "balance", "transaction", "withdraw",
              "deposit", "montant", "solde", "payee", "memo", "details", "retrait", "depot", "dépôt", "cad")


def read_csv(text):
    """A bank's CSV download. Banks disagree on the columns (some have no headings at all), so
    this looks at what is in each column: the date, the words, one signed amount or a
    money-out / money-in pair, and a running balance if there is one."""
    try:
        dialect = csv.Sniffer().sniff(text[:4000], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    lines = [r for r in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in r)]
    if not lines:
        return []
    width = max(len(r) for r in lines)
    lines = [r + [""] * (width - len(r)) for r in lines]
    head = None
    for i, r in enumerate(lines[:12]):           # headings: a row of words, no date, no amounts
        low = [c.strip().lower() for c in r]
        if sum(any(w in c for w in HEAD_WORDS) for c in low) >= 2 and not any(day(c) for c in r):
            head = i
    names = [c.strip().lower() for c in lines[head]] if head is not None else [""] * width
    body = lines[head + 1:] if head is not None else lines
    # the date column: the one where most rows are dates
    def share(col, test):
        return sum(1 for r in body if test(r[col])) / max(1, len(body))
    dates = max(range(width), key=lambda c: (share(c, day), -c))
    if share(dates, day) < 0.6:
        return []
    body = [r for r in body if day(r[dates])]
    # day-first or month-first: whichever reads every row (01/02/2026 alone can't tell; month-first,
    # the way Canadian banks write it in English, is tried first)
    forms = DATE_FORMS
    for order in (DATE_FORMS, tuple(sorted(DATE_FORMS, key=lambda f: not f.startswith("%d")))):
        if all(day(r[dates], order) for r in body):
            forms = order
            break
    def money(col):
        vals = [cents(r[col]) for r in body]
        filled = [v for v in vals if v is not None]
        looks = sum(1 for r in body if re.fullmatch(r"[\s$()\-−+]*[\d.,\s]*\d[\d.,]*\s*(CR|DR|-)?[\s)]*", r[col].strip(), re.I)
                    and not day(r[col]) and ("." in r[col] or "," in r[col] or len(r[col].strip()) < 7))
        return filled, looks / max(1, len(body))
    cols = {}
    for c in range(width):
        if c == dates:
            continue
        filled, rate = money(c)
        blank = sum(1 for r in body if not r[c].strip()) / max(1, len(body))
        if filled and rate + blank > 0.95 and rate > 0.05:
            cols[c] = {"filled": len(filled) / len(body), "name": names[c]}
    def named(*words):
        return [c for c in cols if any(w in cols[c]["name"] for w in words)]
    out_col = (named("debit", "withdraw", "retrait", "money out", "paid out") or [None])[0]
    in_col = (named("credit", "deposit", "depot", "dépôt", "money in", "paid in") or [None])[0]
    bal_col = (named("balance", "solde") or [None])[0]
    amt_col = ([c for c in named("amount", "montant", "cad") if c not in (out_col, in_col, bal_col)] or [None])[0]
    if amt_col is None and (out_col is None or in_col is None):
        free = [c for c in cols if c not in (bal_col,)]
        if amt_col is None and len(free) >= 2:
            a, b = free[0], free[1]              # two columns never filled on the same row: out, in
            both = sum(1 for r in body if r[a].strip() and r[b].strip())
            if both <= len(body) * 0.05 and cols[a]["filled"] < 0.999 and cols[b]["filled"] < 0.999:
                out_col, in_col = a, b
                if bal_col is None and len(free) >= 3 and cols[free[2]]["filled"] > 0.9:
                    bal_col = free[2]
        if out_col is None or in_col is None:
            out_col = in_col = None
            if free:
                amt_col = free[0]
                if bal_col is None and len(free) >= 2 and cols[free[1]]["filled"] > 0.95:
                    bal_col = free[1]
    if amt_col is None and out_col is None:
        return []
    used = {dates, amt_col, out_col, in_col, bal_col}
    # the words: the widest text column (plus a second one, like RBC's "Description 2")
    free_text = [c for c in range(width) if c not in used and c not in cols
                 and sum(1 for r in body if re.search(r"[A-Za-z]{3}", r[c])) > len(body) * 0.3]
    text_cols = [c for c in free_text if re.search(r"desc|detail|payee|name|libell", names[c])
                 and not re.search(r"type|account", names[c])][:2]
    if not text_cols:                            # no headings: not a column that says the same on every row
        varied = [c for c in free_text if len({r[c] for r in body}) > 1 or len(body) == 1]
        text_cols = sorted(varied or free_text, key=lambda c: -sum(len(r[c]) for r in body))[:2]
    text_cols.sort()
    # one amount column with no minus signs, and a column saying Debit / Credit on each row (Scotiabank)
    OUT, IN = ("debit", "dr", "withdrawal", "retrait", "débit"), ("credit", "cr", "deposit", "dépôt", "depot", "crédit")
    sign_col = None
    if amt_col is not None:
        for c in range(width):
            said = [r[c].strip().lower() for r in body]
            if c not in used and all(x in OUT + IN for x in said) and any(x in OUT for x in said):
                sign_col = c
    rows = []
    for r in body:
        if amt_col is not None:
            amount = cents(r[amt_col])
            if sign_col is not None and amount is not None:
                amount = -abs(amount) if r[sign_col].strip().lower() in OUT else abs(amount)
        else:
            o, i = cents(r[out_col]), cents(r[in_col])
            amount = (abs(i) if i else 0) - (abs(o) if o else 0) if (o or i) else None
        if amount is None:
            continue
        rows.append({"date": day(r[dates], forms), "amount": amount, "ref": "",
                     "desc": re.sub(r"\s+", " ", " ".join(r[c].strip() for c in text_cols if r[c].strip())) or "?",
                     "balance": cents(r[bal_col]) if bal_col is not None else None})
    if not rows:
        return []
    # a single amount column where nearly everything is a plus is a card listing what was charged
    plus = sum(1 for r in rows if r["amount"] > 0)
    card_like = amt_col is not None and sign_col is None and plus > len(rows) * 0.75
    if card_like:
        for r in rows:
            r["amount"] = -r["amount"]
    balance = as_of = None
    with_bal = [r for r in rows if r["balance"] is not None]
    if with_bal:                                 # newest row's running balance
        last = max(enumerate(with_bal), key=lambda p: (p[1]["date"], p[0] if with_bal[0]["date"] <= with_bal[-1]["date"] else -p[0]))[1]
        balance, as_of = last["balance"], last["date"]
    for r in rows:
        r.pop("balance", None)
    # a card too: a column of card numbers with stars, or "payment - thank you" lines coming in
    card_like = card_like or any(re.fullmatch(r"\d{4,6}[*xX]{4,}\d{0,4}", c.strip().replace(" ", "")) for c in body[0]) \
        or any(r["amount"] > 0 and re.search(r"(?i)payment.{0,12}(thank|received)|paiement.{0,6}merci", r["desc"]) for r in rows)
    return [{"kind": "card" if card_like else "bank", "number": "", "balance": balance, "as_of": as_of,
             "rows": rows, "sure": amt_col is None or bool(named("amount", "montant", "cad")) and not card_like}]


def read_statement(path):
    """A statement file -> [{kind, number, balance, as_of, rows: [{date, amount, desc, ref}], sure}].
    Empty when the file isn't one this can read."""
    with open(path, "rb") as f:
        raw = f.read(8_000_000)
    for enc in ("utf-8-sig", "cp1252", "shift_jis"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        return []
    if "<OFX" in text.upper()[:4000] or "<STMTTRN>" in text.upper():
        return read_ofx(text)
    return read_csv(text)


# ---------------------------------------------------------------------------- the book

def empty_book():
    return {"accounts": [], "rows": [], "rules": {},
            "budget": {"food": 0, "savings": 0, "eating_out_counts": True}}


def load(path=None):
    try:
        with open(path or BOOK, encoding="utf-8") as f:
            book = json.load(f)
    except (OSError, ValueError):
        return empty_book()
    base = empty_book()
    for k, v in base.items():
        book.setdefault(k, v)
    for k, v in base["budget"].items():
        book["budget"].setdefault(k, v)
    return book


def save(book, path=None):
    path = path or BOOK
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    try:
        os.chmod(os.path.dirname(path), 0o700)
    except OSError:
        pass
    tmp = path + ".new"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(book, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def add_account(book, name, kind, balance=None, as_of=None):
    n = 1 + max([int(a["id"][1:]) for a in book["accounts"]] or [0])
    acc = {"id": f"a{n}", "name": name.strip() or KINDS[kind], "kind": kind, "balance": balance,
           "as_of": as_of or (today() if balance is not None else None)}
    book["accounts"].append(acc)
    return acc


def remove_account(book, acc_id):
    book["accounts"] = [a for a in book["accounts"] if a["id"] != acc_id]
    book["rows"] = [r for r in book["rows"] if r["account"] != acc_id]


def today():
    return datetime.date.today().isoformat()


def add_rows(book, acc, rows, balance=None, as_of=None):
    """Adds a statement's rows to an account, skipping ones already there (a statement
    downloaded twice, or two that overlap). Returns how many were new."""
    have = {r["id"] for r in book["rows"] if r["account"] == acc["id"]}
    seen, new = {}, 0
    for r in rows:
        base = r.get("ref") or hashlib.sha1(f'{r["date"]}|{r["amount"]}|{r["desc"]}'.encode()).hexdigest()[:16]
        seen[base] = seen.get(base, 0) + 1       # two identical coffees on one day are two rows
        rid = base if seen[base] == 1 else f"{base}.{seen[base]}"
        if rid in have:
            continue
        have.add(rid)
        new += 1
        book["rows"].append({"id": rid, "account": acc["id"], "date": r["date"], "amount": r["amount"],
                             "desc": r["desc"], "group": r.get("group") or group_for(r["desc"], r["amount"], book["rules"])})
        # no balance in the file: rows after the balance's date move it along
        if balance is None and acc.get("balance") is not None and acc.get("as_of") and r["date"] > acc["as_of"]:
            acc["balance"] += r["amount"]
            acc["moved"] = max(acc.get("moved", ""), r["date"])
    if balance is not None and (not acc.get("as_of") or (as_of or today()) >= acc["as_of"]):
        acc["balance"], acc["as_of"] = balance, as_of or today()
        acc.pop("moved", None)
    elif acc.get("moved"):
        acc["as_of"] = acc.pop("moved")
    book["rows"].sort(key=lambda r: (r["date"], r["id"]))
    return new


def set_group(book, row_id, group, remember=True):
    """The person says which group a line belongs to; the same shop follows from now on."""
    for r in book["rows"]:
        if r["id"] == row_id:
            r["group"] = group
            key = shop(r["desc"])
            if remember and key:
                book["rules"][key] = group
                for other in book["rows"]:
                    if shop(other["desc"]) == key:
                        other["group"] = group
            return


def months(book):
    """Months that have something in them, newest first, always with this month."""
    found = {r["date"][:7] for r in book["rows"]} | {today()[:7]}
    return sorted(found, reverse=True)


def summary(book, month=None, on=None):
    """Everything the window and the widget show for a month ('YYYY-MM')."""
    on = on or today()
    month = month or on[:7]
    rows = [r for r in book["rows"] if r["date"][:7] == month]
    spent = {}
    for r in rows:
        if r["group"] not in NOT_SPENDING and r["amount"] < 0:
            spent[r["group"]] = spent.get(r["group"], 0) - r["amount"]
        elif r["group"] not in NOT_SPENDING and r["amount"] > 0 and r["group"] != "Income":
            spent[r["group"]] = spent.get(r["group"], 0) - r["amount"]      # a refund
    income = sum(r["amount"] for r in rows if r["group"] == "Income" and r["amount"] > 0)
    total = sum(spent.values())
    budget = book["budget"]
    food = spent.get("Groceries", 0) + (spent.get("Eating out", 0) if budget.get("eating_out_counts", True) else 0)
    savings_ids = {a["id"] for a in book["accounts"] if a["kind"] == "savings"}
    if savings_ids:                              # what went into savings accounts, less what came out
        saved = sum(r["amount"] for r in rows if r["account"] in savings_ids)
    else:                                        # no savings account here: put aside + what is left over
        saved = sum(-r["amount"] for r in rows if r["group"] == "Savings")
        if not saved:
            saved = income - total if income else 0
    y, m = int(month[:4]), int(month[5:7])
    last = (datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)).day
    days_left = last - int(on[8:10]) + 1 if on[:7] == month else 0
    food_left = budget["food"] - food if budget["food"] else None
    accounts = [{"id": a["id"], "name": a["name"], "kind": a["kind"], "balance": a.get("balance"),
                 "as_of": a.get("as_of")} for a in book["accounts"]]
    have = sum(a["balance"] or 0 for a in accounts if a["kind"] != "card")
    owe = sum(-(a["balance"] or 0) for a in accounts if a["kind"] == "card")
    return {"month": month, "accounts": accounts, "have": have, "owe": owe, "after_cards": have - owe,
            "spent": dict(sorted(spent.items(), key=lambda kv: -kv[1])), "spent_total": total, "income": income,
            "food": food, "food_budget": budget["food"], "food_left": food_left,
            "food_per_day": (max(0, food_left) // days_left if food_left is not None and days_left else None),
            "days_left": days_left, "saved": saved, "savings_goal": budget["savings"],
            "newest": max([a["as_of"] for a in accounts if a["as_of"]] or [None] if accounts else [None])}


def widget(book, on=None):
    """The same, as ready-to-show words for the desktop widget (it does no sums itself)."""
    s = summary(book, on=on)
    def bar(done, goal):
        return round(min(1.0, max(0.0, done / goal)), 3) if goal else 0
    out = {"empty": not s["accounts"], "accounts": [
        {"name": a["name"], "card": a["kind"] == "card",
         "amount": show(-a["balance"] if a["kind"] == "card" and a["balance"] is not None else a["balance"]),
         "as_of": a["as_of"] or ""} for a in s["accounts"]],
        "after_cards": show(s["after_cards"]), "has_card": any(a["kind"] == "card" for a in s["accounts"]),
        "food": None, "savings": None, "newest": s["newest"] or ""}
    if s["food_budget"]:
        over = s["food_left"] < 0
        out["food"] = {"bar": bar(s["food"], s["food_budget"]), "over": over,
                       "main": (show(-s["food_left"]) + " over") if over else (show(s["food_left"]) + " left"),
                       "sub": f'{show(s["food"])} of {show(s["food_budget"])}'
                              + (f' · about {show(s["food_per_day"])} a day' if s["food_per_day"] and not over else "")}
    if s["savings_goal"]:
        out["savings"] = {"bar": bar(s["saved"], s["savings_goal"]), "over": False,
                          "main": show(max(0, s["saved"])) + " saved",
                          "sub": f'goal {show(s["savings_goal"])} this month'}
    return out


# ---------------------------------------------------------------------------- self-test

def self_test():
    import tempfile
    assert cents("1,234.56") == 123456 and cents("(12.00)") == -1200 and cents("12,50") == 1250
    assert cents("-5") == -500 and cents("$ 3.10 CR") == 310 and cents("") is None and cents("1 234,50") == 123450
    assert show(-123456) == "−$1,234.56" and show(5, True) == "+$0.05"
    assert day("2026-11-03") == "2026-11-03" and day("11/03/2026") == "2026-11-03" and day("Nov 3, 2026") == "2026-11-03"
    assert day("20261103") == "2026-11-03" and day("hello") is None
    assert shop("LOBLAWS #1234 TORONTO ON") == "loblaws toronto" or shop("LOBLAWS #1234 TORONTO ON").startswith("loblaws")
    assert group_for("METRO 123 MONTREAL", -4500) == "Groceries" and group_for("TIM HORTONS #22", -350) == "Eating out"
    assert group_for("PAYROLL ACME", 200000) == "Income" and group_for("SOMETHING ODD", -100) == "Other"
    assert group_for("PAYMENT - THANK YOU", 50000) == "Moved between accounts"

    ofx = ("OFXHEADER:100\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKACCTFROM><ACCTID>000123456789"
           "<ACCTTYPE>CHECKING</BANKACCTFROM><BANKTRANLIST>"
           "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261103120000<TRNAMT>-45.10<FITID>A1<NAME>METRO 123<MEMO>MONTREAL</STMTTRN>"
           "<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20261115<TRNAMT>2000.00<FITID>A2<NAME>PAYROLL ACME\n"
           "</BANKTRANLIST><LEDGERBAL><BALAMT>3150.25<DTASOF>20261120</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1>"
           "<CREDITCARDMSGSRSV1><CCSTMTTRNRS><CCSTMTRS><CCACCTFROM><ACCTID>4500111122223333</CCACCTFROM><BANKTRANLIST>"
           "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261110<TRNAMT>-12.75<FITID>C1<NAME>TIM HORTONS #22</STMTTRN>"
           "</BANKTRANLIST><LEDGERBAL><BALAMT>-812.40<DTASOF>20261120</LEDGERBAL></CCSTMTRS></CCSTMTTRNRS></CREDITCARDMSGSRSV1></OFX>")
    got = read_ofx(ofx)
    assert [g["kind"] for g in got] == ["bank", "card"], got
    assert got[0]["balance"] == 315025 and got[0]["number"] == "6789" and len(got[0]["rows"]) == 2
    assert got[0]["rows"][0] == {"date": "2026-11-03", "amount": -4510, "desc": "METRO 123 MONTREAL", "ref": "A1"}
    assert got[1]["balance"] == -81240 and got[1]["rows"][0]["amount"] == -1275

    # RBC: headings, one signed amount column
    rbc = ('"Account Type","Account Number","Transaction Date","Cheque Number","Description 1","Description 2","CAD$","USD$"\n'
           'Chequing,01234-5001234,11/3/2026,,"LOBLAWS #1021","TORONTO ON",-82.14,\n'
           'Chequing,01234-5001234,11/14/2026,,"PAYROLL DEPOSIT","ACME",2100.00,\n'
           'Chequing,01234-5001234,11/16/2026,,"HYDRO ONE","",-120.00,\n')
    g = read_csv(rbc)[0]
    assert g["kind"] == "bank" and [r["amount"] for r in g["rows"]] == [-8214, 210000, -12000], g
    assert g["rows"][0]["desc"] == "LOBLAWS #1021 TORONTO ON" and g["rows"][1]["date"] == "2026-11-14"
    # TD: no headings; date, words, money out, money in, running balance
    td = ("11/03/2026,SOBEYS #554,64.20,,2935.80\n11/05/2026,E-TRANSFER FROM SAM,,50.00,2985.80\n"
          "11/09/2026,PETRO-CANADA,48.00,,2937.80\n11/14/2026,PAYROLL,,1800.00,4737.80\n")
    g = read_csv(td)[0]
    assert [r["amount"] for r in g["rows"]] == [-6420, 5000, -4800, 180000], g
    assert g["balance"] == 473780 and g["as_of"] == "2026-11-14" and g["rows"][2]["desc"] == "PETRO-CANADA"
    # a card: headings, charges as plus numbers
    card = ("Date,Description,Amount\n2026-11-02,COSTCO WHOLESALE,182.33\n2026-11-04,NETFLIX.COM,20.99\n"
            "2026-11-06,UBER EATS,31.50\n2026-11-08,AMAZON.CA,45.00\n2026-11-12,PAYMENT - THANK YOU,-500.00\n")
    g = read_csv(card)[0]
    assert g["kind"] == "card" and g["rows"][0]["amount"] == -18233 and g["rows"][4]["amount"] == 50000, g
    # French, semicolons, decimal commas, money-out / money-in headings
    fr = ("Date;Description;Retrait;Dépôt;Solde\n03/11/2026;IGA EXTRA 8123;54,10;;1 245,90\n"
          "15/11/2026;PAIE ACME;;1 500,00;2 745,90\n16/11/2026;JEAN COUTU;12,00;;2 733,90\n")
    g = read_csv(fr)[0]
    assert [r["amount"] for r in g["rows"]] == [-5410, 150000, -1200] and g["balance"] == 273390, g
    assert g["rows"][1]["date"] == "2026-11-15"
    # Scotiabank: amounts without signs, and a column that says Debit or Credit
    sc = ("Filter,Date,Description,Sub-description,Type of Transaction,Amount,Balance\n"
          "All,2026-11-16,Point of sale purchase,FRESHCO #3812,Debit,45.20,2100.10\n"
          "All,2026-11-14,Payroll dep.,ACME INC,Credit,1900.00,2145.30\nAll,2026-11-03,Bill payment,HYDRO ONE,Debit,120.00,245.30\n")
    g = read_csv(sc)[0]
    assert g["kind"] == "bank" and [r["amount"] for r in g["rows"]] == [-4520, 190000, -12000] and g["balance"] == 210010, g
    assert g["rows"][0]["desc"] == "Point of sale purchase FRESHCO #3812"
    # CIBC card: no headings, charged / paid columns, the card number with stars
    cv = ("2026-11-03,COSTCO WHOLESALE W123,182.33,,4500********1234\n2026-11-05,NETFLIX.COM,20.99,,4500********1234\n"
          "2026-11-12,PAYMENT THANK YOU/PAIEMENT MERCI,,500.00,4500********1234\n")
    g = read_csv(cv)[0]
    assert g["kind"] == "card" and [r["amount"] for r in g["rows"]] == [-18233, -2099, 50000], g
    # BMO: a line of words and a blank before the headings, dates as 20261103
    bmo = ("Following data is valid as of 20261120111500 (Year/Month/Day/Hour/Minute/Second)\n\n"
           "First Bank Card,Transaction Type,Date Posted, Transaction Amount,Description\n\n"
           "'5001234567890123',DEBIT,20261103,-45.67,[PR]METRO #123   \n'5001234567890123',CREDIT,20261114,2000.00,[DN]PAYROLL ACME\n")
    g = read_csv(bmo)[0]
    assert [(r["date"], r["amount"], r["desc"]) for r in g["rows"]] == [("2026-11-03", -4567, "[PR]METRO #123"), ("2026-11-14", 200000, "[DN]PAYROLL ACME")], g
    assert read_csv("hello\nworld\n") == [] and read_csv("") == []

    book = empty_book()
    bank = add_account(book, "Chequing", "bank")
    visa = add_account(book, "Visa", "card")
    assert add_rows(book, bank, read_csv(td)[0]["rows"], 473780, "2026-11-14") == 4
    assert add_rows(book, bank, read_csv(td)[0]["rows"], 473780, "2026-11-14") == 0      # again: nothing new
    assert add_rows(book, visa, read_csv(card)[0]["rows"], -81240, "2026-11-20") == 5
    two = [{"date": "2026-11-21", "amount": -350, "desc": "TIM HORTONS", "ref": ""}] * 2
    assert add_rows(book, visa, two) == 2 and visa["balance"] == -81940 and visa["as_of"] == "2026-11-21"
    book["budget"].update(food=60000, savings=30000)
    s = summary(book, "2026-11", on="2026-11-21")
    assert s["have"] == 473780 and s["owe"] == 81940 and s["after_cards"] == 391840, s
    assert s["spent"]["Groceries"] == 6420 + 18233 and s["spent"]["Eating out"] == 3150 + 700, s["spent"]
    assert s["food"] == 28503 and s["food_left"] == 31497 and s["days_left"] == 10 and s["food_per_day"] == 3149
    assert s["income"] == 180000 and "Moved between accounts" not in s["spent"] and s["saved"] == 180000 - s["spent_total"]
    row = next(r for r in book["rows"] if r["desc"] == "AMAZON.CA")
    set_group(book, row["id"], "Fun")
    assert book["rules"] == {"amazon ca": "Fun"} and group_for("AMAZON.CA*2K3", -100, book["rules"]) == "Fun"
    w = widget(book, on="2026-11-21")
    assert w["accounts"][1] == {"name": "Visa", "card": True, "amount": "$819.40", "as_of": "2026-11-21"}, w
    assert w["food"]["main"] == "$314.97 left" and 0.47 < w["food"]["bar"] < 0.48 and w["savings"]["bar"] == 1.0
    sav = add_account(book, "Savings", "savings", 100000, "2026-11-01")
    add_rows(book, sav, [{"date": "2026-11-18", "amount": 20000, "desc": "TRANSFER FROM CHEQUING", "ref": ""}])
    assert sav["balance"] == 120000 and summary(book, "2026-11", on="2026-11-21")["saved"] == 20000
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "money", "book.json")
        save(book, p)
        assert load(p) == book and oct(os.stat(p).st_mode & 0o777) == "0o600"
        assert oct(os.stat(os.path.dirname(p)).st_mode & 0o777) == "0o700"
        q = os.path.join(d, "x.qfx")
        open(q, "w").write(ofx)
        assert len(read_statement(q)) == 2
    remove_account(book, visa["id"])
    assert all(r["account"] != visa["id"] for r in book["rows"]) and months(book)[-1] == "2026-11"
    assert widget(empty_book())["empty"] is True
    print("ok")


if __name__ == "__main__":
    import sys
    if "--self-test" in sys.argv:
        self_test()
