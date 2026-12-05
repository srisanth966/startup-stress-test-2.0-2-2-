from dataclasses import replace

import pandas as pd
import streamlit as st

from market_model import CompetitorEvent, run_market_case
from ollama_research import MOVES as COMPETITOR_MOVES


def apply_research_draft(key, draft):
    st.session_state.update({
        f"{key}-rival-enabled": True,
        f"{key}-rival-select": draft["name"],
        f"{key}-rival-name": draft["name"],
        f"{key}-rival-move": draft["move"],
        f"{key}-rival-source": draft["source"],
        f"{key}-rival-start": draft["start"],
        f"{key}-rival-duration": draft["duration"],
        f"{key}-rival-loss": draft["loss"],
    })


def show_competitor_controls(key, saved, evidence, research=None):
    with st.expander("Simulate a competitor move"):
        if research:
            draft = research["stress_test"]
            label = "Load the demo scenario" if research.get("curated") else "Use Ollama's suggested scenario"
            st.caption(f"Test {draft['move'].lower()} against {draft['name']}.")
            st.button(label, key=f"{key}-rival-use-draft",
                      on_click=apply_research_draft, args=(key, draft))
        enabled = st.checkbox("Include a competitor stress test", saved.get("enabled", False),
                              key=f"{key}-rival-enabled")
        if not enabled:
            return {**saved, "enabled": False}

        names = {row["Competitor"].strip() for row in evidence["competitors"]
                 if row.get("Competitor") and row["Competitor"].strip()}
        if research:
            names.update(row["name"] for row in research["competitors"])
        new_competitor = "Enter a name"
        choices = [new_competitor, *sorted(names - {new_competitor})]
        saved_name = saved.get("name", "")
        default = choices.index(saved_name) if saved_name in choices else 0
        selected = st.selectbox("Competitor from your research", choices, index=default,
                                key=f"{key}-rival-select")
        name = selected
        if selected == new_competitor:
            name = st.text_input("Competitor name", saved_name, max_chars=100,
                                 placeholder="For example, a new inventory app", key=f"{key}-rival-name").strip()
        move = st.selectbox("Competitor move", COMPETITOR_MOVES,
                            index=COMPETITOR_MOVES.index(saved.get("move", COMPETITOR_MOVES[0])),
                            key=f"{key}-rival-move")
        source = st.text_input("Source for the scenario (optional)", saved.get("source", ""),
                               placeholder="Source URL or customer interview", key=f"{key}-rival-source")
        a, b, c = st.columns(3)
        start = a.number_input("Starts in month", 1, 12, saved.get("start", 4), key=f"{key}-rival-start")
        duration = b.number_input("Months the move lasts", 1, 13 - start, min(saved.get("duration", 3), 13 - start),
                                  key=f"{key}-rival-duration")
        loss = c.slider("Additional demand lost (percentage points)", 0, 100, saved.get("loss", 15),
                        key=f"{key}-rival-loss")
        st.caption("Set the demand loss to a plausible stress assumption. A rival's price or feature announcement alone does not tell you how many customers will switch.")

        st.markdown("**Responses to compare**")
        a, b = st.columns(2)
        price_cut = a.slider("Our price cut (%)", 0, 100, saved.get("price_cut", 5), key=f"{key}-rival-cut")
        marketing = b.number_input("Extra marketing per affected month (INR)", 0, value=saved.get("marketing", 5000),
                                   step=500, key=f"{key}-rival-marketing")
        a, b = st.columns(2)
        recovery = a.slider("Demand loss recovered by improving the offer (percentage points)", 0, 100,
                            min(saved.get("recovery", 5), loss), key=f"{key}-rival-recovery")
        recovery = min(recovery, loss)
        cost = b.number_input("Cost of improving the offer per affected month (INR)", 0,
                              value=saved.get("cost", 2500), step=500, key=f"{key}-rival-cost")
        st.caption("Price changes use your price elasticity. Marketing uses your extra orders per INR 1,000. Offer improvements use the recovery and cost you enter.")
    return dict(enabled=True, name=name, move=move, source=source, start=start, duration=duration,
                loss=loss, price_cut=price_cut, marketing=marketing, recovery=recovery, cost=cost)


def show_competitor_results(inputs, realistic_case, baseline, config, macro_costs):
    event = CompetitorEvent(config["start"], config["duration"], config["loss"] / 100)
    responses = [
        ("Hold price and spend", event),
        ("Cut our price", replace(event, response_price_cut=config["price_cut"] / 100)),
        ("Increase marketing", replace(event, extra_marketing=config["marketing"])),
        ("Improve the offer", replace(event, demand_loss_recovery=config["recovery"] / 100,
                                     differentiation_cost=config["cost"])),
    ]
    compared = [(label, run_market_case(inputs, realistic_case, cost_multipliers=macro_costs,
                                       competitor_event=variant)) for label, variant in responses]

    st.subheader("Competitor move and response comparison")
    rival = config["name"] or "Competitor"
    last_month = event.start_month + event.duration - 1
    st.text(f"{rival} · {config['move']} · months {event.start_month}–{last_month}")
    if config["source"].strip():
        st.text(f"Source informing the scenario: {config['source'].strip()}")
    st.caption(f"The test assumes {config['loss']} percentage points of additional demand loss during the event. "
               "Each response runs on the same 1,000 demand paths as the realistic case.")

    no_response = compared[0][1]
    baseline_profit = sum(baseline.profit)
    response_profit = sum(no_response.profit)
    st.dataframe(pd.DataFrame([
        {"Response": label, "Avg. sales during move (units/month)": round(
            sum(result.average_sales[event.start_month - 1:last_month]) / event.duration, 1),
         "12-month revenue (INR)": round(sum(result.revenue)),
         "12-month profit (INR)": round(sum(result.profit)),
         "Profit change vs no move (INR)": round(sum(result.profit) - baseline_profit),
         "Month-12 cash (INR)": round(result.cash[-1]),
         "Mean runway (months)": round(result.average_months_funded, 1),
         "12-month survival (%)": round(100 * result.survival, 1)}
        for label, result in [("Realistic baseline without this move", baseline), *compared]
    ]), hide_index=True)

    st.line_chart(pd.DataFrame({
        "Month": range(13), "Realistic baseline": baseline.cash,
        **{label: result.cash for label, result in compared},
    }), x="Month", y_label="Mean cash balance (INR)")
    if config["marketing"] and not inputs.orders_per_thousand:
        st.caption("The marketing response adds spending only. Set Extra orders per INR 1,000 spent to model a sales response.")

    choice, outcome = max(compared, key=lambda item: (item[1].survival, sum(item[1].profit)))
    st.caption("The suggested response prioritizes survival. If survival ties, it favors higher 12-month profit.")
    if outcome is no_response:
        st.write("Holding price and spend performs best under these assumptions. Update the inputs as you gather evidence.")
    else:
        st.write(f"Test this response first — {choice}. Compared with holding price and spend, "
                 f"simulated survival moves from {no_response.survival:.1%} to {outcome.survival:.1%}, "
                 f"and average 12-month profit changes by INR {sum(outcome.profit) - response_profit:+,.0f}.")
