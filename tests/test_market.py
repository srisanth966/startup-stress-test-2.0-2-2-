from pathlib import Path
from streamlit.testing.v1 import AppTest
import business_features
from market_model import MarketInputs, Scenario, run_market_case


def test_setup_and_operating_profit():
    p = MarketInputs(100000, 25000, 500, 500, 500, 250, 120, 60000, 0, 0, 0, 0, 1)
    result = run_market_case(p, Scenario("Realistic"), runs=3)
    assert result.cash[:2] == (75000, 80000)
    assert result.revenue[0] == 125000
    assert result.first_profitable_month == 1 and result.setup_payback_month == 5


def test_workspace_and_inflation(monkeypatch, tmp_path):
    monkeypatch.setattr(business_features, "DATABASE", tmp_path / "test.sqlite3")
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "application" / "app.py"), default_timeout=60).run()
    def button(label):
        return next(item for item in app.button if item.label == label)
    def number(label):
        return next(item for item in app.number_input if item.label == label)
    button("Run 1,000 simulations").click().run()
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["12-month survival with inflation"] == "21.8%"
    button("Save this business").click().run()
    assert not app.exception
    assert business_features.read_businesses()["Demo"]["result"]["Survival (%)"] == 35
    number("Equipment and fit-out (INR)").set_value(25000).run()
    assert next(m.value for m in app.metric if m.label == "Cash available after setup") == "INR 75,000"
    button("Save this business").click().run()
    assert business_features.read_businesses()["Demo"]["result"] is None
    number("Pilot units sold").set_value(100.0)
    number("Pilot days observed").set_value(5)
    number("Planned operating days per month").set_value(25).run()
    assert next(m.value for m in app.metric if m.label == "Pilot sales run rate").startswith("500 ")

    pilot = next(item for item in app.checkbox if item.label == "Use pilot run rate as typical demand")
    pilot.check().run()
    assert not app.exception
    assert any("Typical monthly orders: 500." in item.value for item in app.caption)
    button("Run 1,000 simulations").click().run()
    assert not app.exception
    assert any("Worst, realistic, and best outcomes" == item.value for item in app.subheader)
