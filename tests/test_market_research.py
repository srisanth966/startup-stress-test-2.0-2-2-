import pytest

from market_research import analyze_market_research, parse_competitors, parse_customers, parse_sales


def test_empty_and_zero_sales():
    result = analyze_market_research({})
    assert result["monthly_demand"] is None and result["price"] is None
    assert "paid pilot" in result["next_step"]
    assert analyze_market_research({"pilot_days": 5})["monthly_demand"] == 0


def test_market_benchmark():
    rows, errors = parse_competitors(
        "competitor,offer,locality,selling unit,price,currency,source\n"
        "Fictional A,Lunch,Madurai,meal,140,INR,Menu A\n"
        "Fictional B,Lunch,Madurai,meal,160,INR,Menu B\n"
        "Fictional C,Plan,Madurai,subscription,2000,INR,Menu C\n"
        "Fictional D,Lunch,Madurai,meal,2,USD,Menu D\n"
        "Fictional E,Lunch,Madurai,meal,150,INR,\n"
        "Fictional F,Lunch,Madurai,meal,invalid,INR,Menu F\n"
    )
    assert len(errors) == 1 and len(rows) == 5
    evidence = dict(city="Madurai", target_unit="meal", competitors=[*rows, rows[0]],
                    pilot_units=100, pilot_days=5, planned_days=25, pilot_source="Pilot log")
    result = analyze_market_research(evidence, 165)
    assert result["monthly_demand"] == 500
    assert result["price"] == 150 and result["price_difference"] == 15
    assert result["offer_count"] == result["competitor_count"] == 2
    assert result["range"] == (140, 160)
    assert analyze_market_research(dict(evidence, competitors=rows[:1]))["offer_count"] == 1
    assert {r["Benchmark status"] for r in result["review"]} == {
        "Included", "Different selling unit", "Different currency", "Add a source", "Duplicate offer observation"}


def test_sales_csv_keeps_valid_rows_and_distinct_ids():
    sales, errors = parse_sales(
        "date,quantity,record id\n2026-12-01,20,a\n2026-12-01,20,a\n2026-12-01,20,b\n"
        "2026-12-02,0,c\nbad,5,d\n2026-12-03,-1,e\n")
    assert sum(row["Quantity"] for row in sales) == 40
    assert len(sales) == 3 and len(errors) == 2


def test_customer_import_preserves_evidence_type_and_sample_notes():
    rows, errors = parse_customers("customer,need,evidence type,source,notes\nStudents,Lunch,Interview,Log,8 of 12 interested\n")
    assert not errors
    assert rows[0]["Evidence Type"] == "Interview"
    assert rows[0]["Notes"] == "8 of 12 interested"
    with pytest.raises(ValueError, match="Required columns"):
        parse_customers("customer\nStudents\n")
