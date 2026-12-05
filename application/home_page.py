"""Review overview shown on the Home tab."""

import streamlit as st


def open_simulator():
    st.session_state["project_page"] = "Simulator"


def show_home():
    st.markdown(
        """
        <style>
        .sst-home {
            border: 1px solid #31536b; border-radius: 22px;
            padding: clamp(26px, 4vw, 52px);
            background: radial-gradient(ellipse at top right, #254b60, transparent 57%),
                        linear-gradient(125deg,#132035,#10283a);
        }
        .sst-home .sst-context { color: #91ead5; margin: 0 0 .55rem; font-weight: 650; }
        .sst-home h1 { margin: 0 0 .6rem; padding: 0; font-size: clamp(2.3rem, 6vw, 4.4rem);
                       line-height: 1.05; letter-spacing: -.05em; color: #eff7ff; }
        .sst-home .sst-intro { margin: 0; max-width: 38rem; color: #c6d8e8; font-size: 1.1rem; }
        .sst-home-feature { min-height: 8.5rem; height: 100%; border: 1px solid #294058;
           border-radius: 14px; padding: 1rem 1.1rem; background: #152235; }
        .sst-home-feature h3 { padding: 0; margin: 0 0 .35rem; color: #92e7d0; font-size: 1rem; }
        .sst-home-feature p { margin: 0; color: #c6d8e8; }
        </style>
        <section class="sst-home">
          <p class="sst-context">THE BOYS · PS-FIN-02 · Review 1</p>
          <h1>StartupStressTest</h1>
          <p class="sst-intro">Test demand, pricing, and cash runway before you spend
            money launching a business.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.button("Open simulator", type="primary", on_click=open_simulator)

    st.header("Cloud-kitchen demo")
    st.caption("Verified results from the default preset and 1,000 simulated paths.")
    baseline, inflation, funding = st.columns(3)
    baseline.metric("Baseline survival", "35.0%")
    inflation.metric("Survival under inflation", "21.8%", "-13.2 percentage points")
    funding.metric("Extra cash for 90% simulated survival", "₹72,840")

    st.header("What we built")
    features = (
        ("Validate the market", "Record customer evidence, estimate demand from pilot sales, find nearby competitor leads, and compare sourced offers in the same market and unit."),
        ("Model the business", "Enter launch and operating costs. Track revenue, profit, break-even sales volume, and setup-cost payback."),
        ("Compare three scenarios", "Test best, realistic, and worst cases. Change demand, price, marketing, supply costs, capacity, and competitive pressure."),
        ("Decide what to change", "Compare monthly sales against each scenario’s break-even target. Ask the built-in advisor or connect an installed Ollama model to explain the simulation."),
        ("Forecast demand and costs", "Backtest demand on sample datasets or upload your own. Stress-test costs using the bundled London Strategic Edge inflation forecast, CPI, USD/INR, and Brent."),
        ("Manage multiple businesses", "Save workspaces and compare saved results. Create local search and FAQ suggestions for your offer."),
    )
    columns = st.columns(2)
    for index, (heading, description) in enumerate(features):
        columns[index % 2].markdown(
            f'<section class="sst-home-feature"><h3>{heading}</h3><p>{description}</p></section>',
            unsafe_allow_html=True,
        )

    st.caption("Competitor leads help you find businesses to research. The price benchmark uses the offers and sources you record.")
