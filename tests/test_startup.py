from pathlib import Path

from streamlit.testing.v1 import AppTest

from engine import simulate_cash, simulate_many_years


def cloud_kitchen(cash=100_000, multipliers=None):
    return simulate_many_years(
        cash, 250, 400, 750, 250, 120, 70_000,
        demand_multipliers=multipliers,
    )


def test_cash_runway():
    flow, balances, shortfall = simulate_cash(100_000, 400, 250, 120, 70_000)
    assert (flow, balances[-1], shortfall) == (-18_000, -8_000, 6)


def test_simulation_is_repeatable():
    first = cloud_kitchen()
    assert first == cloud_kitchen()
    assert first[0] == 350


def test_minimum_cash_for_90_percent_survival():
    assert cloud_kitchen(cash=172_840)[0] >= 900
    assert cloud_kitchen(cash=172_839)[0] < 900


def test_seasonal_demand():
    seasonal = [1, 1, 1, 1, 1, 1, 0.75, 0.75, 1, 1.25, 1.25, 1]
    assert cloud_kitchen(multipliers=[1] * 12) == cloud_kitchen()
    assert cloud_kitchen(multipliers=seasonal)[0] == 239


def test_dashboard_and_advisor_without_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "application" / "app.py"), default_timeout=45).run()
    assert not app.exception

    next(button for button in app.button if button.label == "Run 1,000 simulations").click().run()
    assert not app.exception
    metrics = {item.label: item.value for item in app.metric}
    assert metrics["12-month simulated survival rate"] == "35.0%"
    assert metrics["Additional starting cash (INR)"] == "72,840"

    app.chat_input[0].set_value("How much extra cash do I need for 90% survival?").run()
    assert not app.exception
    assert "72,840" in app.chat_message[-1].markdown[0].value
