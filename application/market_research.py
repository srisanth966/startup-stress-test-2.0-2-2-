import csv
from datetime import date
from io import StringIO
from math import isfinite
from statistics import median


def clean(value):
    return str(value if value is not None else "").strip()


def normalize(value):
    return " ".join(clean(value).casefold().split())


def price_number(value):
    number = float(value)
    if not isfinite(number) or number < 0:
        raise ValueError("Enter a finite, nonnegative price or quantity.")
    return number


def read_csv(content, required, convert):
    reader = csv.DictReader(StringIO(content.lstrip("\ufeff")), skipinitialspace=True)
    headers = [normalize(field) for field in (reader.fieldnames or [])]
    missing = set(required) - set(headers)
    if missing or len(headers) != len(set(headers)):
        raise ValueError("Use unique column names. Required columns: " + ", ".join(required))
    reader.fieldnames = headers
    records, errors, seen = [], [], set()
    for row in reader:
        try:
            record = convert(row)
        except (ValueError, TypeError, KeyError) as error:
            errors.append(f"Row {reader.line_num}: {error}")
            continue
        identity = tuple(normalize(value) for value in record.values())
        if identity not in seen:
            records.append(record)
            seen.add(identity)
    return records, errors


def parse_sales(content, date_column="date", quantity_column="quantity"):
    date_column, quantity_column = normalize(date_column), normalize(quantity_column)

    def convert(row):
        raw_date = clean(row[date_column])
        try:
            day = date.fromisoformat(raw_date)
        except ValueError:
            import pandas as pd
            timestamp = pd.to_datetime(raw_date, dayfirst=True, errors="coerce")
            if pd.isna(timestamp):
                raise ValueError("Enter a valid sales date.") from None
            day = timestamp.date()
        return {"Date": day.isoformat(), "Quantity": price_number(row[quantity_column]),
                "Record ID": clean(row.get("record id"))}

    return read_csv(content, (date_column, quantity_column), convert)


def parse_competitors(content):
    columns = ("competitor", "offer", "locality", "selling unit", "price", "currency", "source")

    def convert(row):
        if not all(clean(row[field]) for field in columns[:-1]):
            raise ValueError("Include competitor, offer, locality, selling unit, price and currency.")
        return {"Competitor": clean(row["competitor"]), "Offer": clean(row["offer"]),
                "Locality": clean(row["locality"]), "Selling unit": clean(row["selling unit"]),
                "Price (INR)": price_number(row["price"]), "Currency": clean(row["currency"]).upper(),
                "Source": clean(row["source"]), "Notes": clean(row.get("notes"))}

    return read_csv(content, columns, convert)


def parse_customers(content):
    columns = ("customer", "need", "evidence type", "source", "notes")

    def convert(row):
        if not clean(row["customer"]) or not clean(row["need"]):
            raise ValueError("Include a customer segment and need.")
        return {field.title(): clean(row[field]) for field in columns}

    return read_csv(content, columns, convert)


def analyze_market_research(evidence, proposed_price=None):
    location = normalize(evidence.get("benchmark_market", evidence.get("city")))
    unit = normalize(evidence.get("target_unit"))
    matches, review = {}, []
    for row in evidence.get("competitors", []):
        if not any(row.get(field) for field in ("Competitor", "Offer", "Price (INR)", "Source")):
            continue
        name = normalize(row.get("Competitor"))
        offer = normalize(row.get("Offer"))
        market = normalize(row.get("Locality"))
        row_unit = normalize(row.get("Selling unit"))
        currency = normalize(row.get("Currency") or "INR")
        try:
            price = price_number(row.get("Price (INR)"))
        except (TypeError, ValueError):
            price = None
        if not name or not offer or price is None:
            status = "Add a competitor, offer and valid price"
        elif not clean(row.get("Source")):
            status = "Add a source"
        elif currency != "inr":
            status = "Different currency"
        elif not unit or row_unit != unit:
            status = "Different selling unit"
        elif not location or location != market:
            status = "Enter a matching locality or market"
        elif (name, offer, market, row_unit, price) in matches:
            status = "Duplicate offer observation"
        else:
            status = "Included"
            matches[(name, offer, market, row_unit, price)] = price
        review.append({"Competitor": row.get("Competitor"), "Offer": row.get("Offer"), "Benchmark status": status})
    prices = list(matches.values())
    benchmark = median(prices) if prices else None
    units, days = evidence.get("pilot_units", 0), evidence.get("pilot_days", 0)
    planned_days = evidence.get("planned_days", 30)
    demand = units / days * planned_days if days > 0 and planned_days > 0 else None
    segments = sorted({clean(row.get("Customer")) for row in evidence.get("customers", []) if clean(row.get("Customer"))})
    if demand is None:
        next_step = "Run a paid pilot. Record units sold, selling price and all operating days, including days with zero sales."
    elif not clean(evidence.get("pilot_source")):
        next_step = "Attach a sales log or reference for the pilot so someone else can review the demand estimate."
    elif len({entry[0] for entry in matches}) < 2:
        next_step = "Collect dated prices from at least two competitors for the same offer and selling unit."
    else:
        next_step = "Run a second paid pilot at a different price. Track orders and contribution per operating day."
    return {
        "monthly_demand": demand, "demand_unit": evidence.get("target_unit"), "observed_days": days,
        "price": benchmark, "price_currency": "INR", "offer_count": len(prices),
        "competitor_count": len({entry[0] for entry in matches}),
        "range": (min(prices), max(prices)) if prices else None,
        "price_difference": proposed_price - benchmark if proposed_price is not None and prices else None,
        "review": review, "segments": segments, "next_step": next_step,
    }
