import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ollama_research


@pytest.mark.parametrize("provider", ["Ollama", "Tavily"])
def test_live_salon_search_can_feed_competitor_scenario(monkeypatch, provider):
    # Short excerpts from the official pages. HTTP responses are simulated.
    sources = [
        {"title": "SalonWings Pricing", "url": "https://salonwings.com/pricing",
         "content": "Quarterly Plan Rs.6,500 Rs.5,500 + 18% GST extra. Validity 90 days."},
        {"title": "Invoay Salon Billing Software", "url": "https://invoay.com/salon-billing-software/",
         "content": "Invoay starts at ₹674/month (₹8,089/year + GST) for one branch with unlimited users and bills."},
    ]
    rivals = [
        dict(name="SalonWings", product="Quarterly Plan", customer="Salons", market="India",
             features="Salon management", source_id=1, quote="Validity 90 days.", price_source_id=1,
             price_quote="Rs.5,500 + 18% GST extra", price_unit="Per quarter plus GST"),
        dict(name="Invoay", product="Start", customer="Small salons", market="India",
             features="Billing", source_id=2, quote="for one branch with unlimited users and bills",
             price_source_id=2, price_quote="₹8,089/year + GST", price_unit="Per branch per year plus GST"),
    ]
    reply = dict(customer_hypothesis="Salon owners need easier bookings.", open_question="How are bookings handled now?",
                 competitors=rivals, stress_test=dict(competitor="SalonWings", move="Price cut or discount",
                                                     source_id=1, quote=rivals[0]["quote"],
                                                     rationale="A rival promotion could attract the same customers."))
    queries = []
    search_endpoint = ollama_research.TAVILY_SEARCH_ENDPOINT if provider == "Tavily" else ollama_research.SEARCH_ENDPOINT

    def post(endpoint, payload, *, timeout, headers=None):
        if endpoint == search_endpoint:
            assert headers == {"Authorization": "Bearer test-key"}
            if provider == "Tavily":
                assert payload["search_depth"] == "basic"
            queries.append(payload["query"])
            return {"results": sources}
        assert endpoint == ollama_research.LOCAL_CHAT_ENDPOINT
        assert payload["model"] == "startup-analyst"
        return {"message": {"content": json.dumps(reply)}}

    monkeypatch.setenv("OLLAMA_API_KEY", "test-key")
    if provider == "Tavily":
        monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    else:
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setattr(ollama_research, "post_json", post)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "application" / "app.py"), default_timeout=45).run()

    def find(widgets, label):
        return next(widget for widget in widgets if widget.label == label)

    find(app.text_input, "Describe your business idea").set_value("Appointment booking software for independent salons")
    find(app.selectbox, "Business preset").select("Custom startup").run()
    find(app.text_input, "Target customers for competitor search").set_value("Independent salon owners")
    find(app.radio, "Evidence source").set_value("Live web search").run()
    find(app.button, "Find competitors and draft a stress test").click().run()
    assert not app.exception
    assert len(queries) == 2 and all("salon" in query and "India" in query for query in queries)
    results = next(table.value for table in app.dataframe if "Public price (INR)" in table.value.columns)
    assert list(results["Public price (INR)"]) == [5500, 8089]
    find(app.button, "Use Ollama's suggested scenario").click().run()
    assert find(app.checkbox, "Include a competitor stress test").value
    assert find(app.selectbox, "Competitor from your research").value == "SalonWings"
    find(app.button, "Run 1,000 simulations").click().run()
    assert not app.exception
    assert any(item.value == "Competitor move and response comparison" for item in app.subheader)
