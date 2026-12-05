import json

from demand_training import DEMO_DATA, fit_demand


def test_public_training_sets_have_held_out_dates():
    samples = json.loads(DEMO_DATA.read_text(encoding="utf-8"))
    assert len(samples) >= 2
    for rows in samples.values():
        report = fit_demand(rows)
        assert report["training_days"] + report["test_days"] == len(rows)
        assert report["test_days"] > 0
        assert report["ridge"]["mae"] >= 0
        assert report["baseline"]["mae"] >= 0
        assert len(report["forecast"]) == 28
        assert report["forecast"][0]["Date"] > report["test_end"]


def test_forecast_applies_monthly_inputs_and_keeps_source(monkeypatch, tmp_path):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    import business_features
    from demand_training import monthly_demand_range

    monkeypatch.setattr(business_features, "DATABASE", tmp_path / "forecast-workspaces.sqlite3")
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "application" / "app.py"), default_timeout=45).run()

    def button(label):
        return next(widget for widget in app.button if widget.label == label)

    def number(label):
        return next(widget for widget in app.number_input if widget.label == label)

    sample = "UK online retail"
    selector = next(widget for widget in app.selectbox if widget.label == "Demand training data")
    selector.select(sample).run()

    samples = json.loads(DEMO_DATA.read_text(encoding="utf-8"))
    expected = monthly_demand_range(fit_demand(samples[sample]))
    button("Apply forecast to simulation").click().run()
    assert not app.exception
    assert [number(label).value for label in ("Quiet month orders", "Monthly orders", "Busy month orders")] == expected
    assert any("Demand source: Public sample · UK online retail" in item.value for item in app.caption)

    button("Run 1,000 simulations").click().run()
    assert not app.exception
    button("Save this business").click().run()
    saved = business_features.read_businesses()["Demo"]
    assert saved["inputs"]["forecast_assumption"]["source"] == sample
    assert saved["inputs"]["forecast_assumption"]["demand"] == expected
    assert saved["result"]

    number("Monthly orders").set_value(expected[1] + 1).run()
    assert not any("Demand source: Public sample" in item.value for item in app.caption)
