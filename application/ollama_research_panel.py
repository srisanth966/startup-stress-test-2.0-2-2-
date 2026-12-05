import json
from pathlib import Path

import pandas as pd
import streamlit as st

from inventory_demo import inventory_demo
from ollama_research import MODEL, live_search_provider, research_competitors


def show_ollama_research(key, offer, customer, market):
    st.markdown("**Research competitors and draft a scenario**")
    mode = st.radio("Evidence source", ["Ready-to-run inventory demo", "Live web search", "Bundled inventory sample"], horizontal=True,
                    key=f"{key}-ollama-research-mode")
    demo = mode == "Ready-to-run inventory demo"
    sample = mode == "Bundled inventory sample"
    bundled = demo or sample
    ready = bundled or bool(offer.strip() and customer.strip() and market)
    provider, _ = live_search_provider()
    can_search = bundled or bool(provider)
    if demo:
        st.caption("Load an example using three public product pages. This demo works without Ollama or an API key.")
    elif sample:
        st.caption("The offline sample uses three public product pages for Indian inventory software. Ollama analyzes their saved excerpts on this laptop.")
    elif provider:
        st.caption(f"Search provider: {provider}. It receives the product, customer, and market search terms. The Ollama research model runs on your laptop.")
    else:
        st.caption("Set TAVILY_API_KEY or OLLAMA_API_KEY for live web search. You can run the bundled inventory sample without a key.")

    signature = (mode,) if bundled else (mode, offer, customer, market)
    result_key = f"{key}-ollama-research-result"
    if st.button("Find competitors and draft a stress test", key=f"{key}-ollama-research",
                 disabled=not (ready and can_search)):
        st.session_state.pop(result_key, None)
        try:
            with st.spinner("Loading the demo…" if demo else f"Finding and analyzing competitors with {MODEL}…"):
                if demo:
                    result = inventory_demo()
                elif sample:
                    path = (Path(__file__).resolve().parents[1] / "data" / "inventory_research_sample.json")
                    result = research_competitors("Inventory and billing software", "Independent retailers", "India",
                                                  evidence=json.loads(path.read_text(encoding="utf-8")))
                else:
                    result = research_competitors(offer, customer, market)
        except (OSError, ValueError) as error:
            st.warning(str(error))
        else:
            st.session_state[result_key] = (signature, result)

    cached_signature, result = st.session_state.get(result_key, (None, None))
    if cached_signature != signature:
        return None
    if demo:
        st.caption("Curated example from saved source excerpts. Check the original pages for current terms.")
    st.text(f"Customer hypothesis — {result['customer_hypothesis']}")
    st.text(f"Question to validate — {result['open_question']}")
    st.dataframe(pd.DataFrame([
        {"Competitor": row["name"], "Product": row["product"], "Customers": row["customer"],
         "Market served": row["market"], "Key features": row["features"],
         "Public price (INR)": row["price"], "Billing unit": row["price_unit"], "Source": row["source"]}
        for row in result["competitors"]
    ]), hide_index=True, column_config={"Source": st.column_config.LinkColumn("Source")})
    for row in result["competitors"]:
        st.text(f"{row['name']} evidence — {row['quote']}")
        if row["price"] is not None:
            st.text(f"Price evidence — {row['price_quote']}")
            st.link_button(f"Open {row['name']} pricing source", row["price_source"])
        else:
            st.caption("Price unavailable in the retrieved evidence.")

    draft = result["stress_test"]
    st.text(f"Suggested stress test — {draft['name']} · {draft['move']}")
    st.text(draft["rationale"])
    st.caption("The move is hypothetical. The simulator starts with a 15 percentage-point demand-loss assumption for months 4–6 and lets you edit it.")
    if bundled:
        st.caption("Use the sample with an inventory-software idea to bring it into a simulation.")
        if "inventory" not in offer.casefold() or market != "India":
            return None
    return {**result, "curated": demo}
