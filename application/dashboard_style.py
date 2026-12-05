"""Visual presentation for the Streamlit dashboard."""

from html import escape

import streamlit as st


def show_dashboard_header():
    st.markdown(
        """
        <style>
        .stMainBlockContainer { max-width: 1210px; padding-top: 3.25rem; }
        .sst-hero {
          position: relative; overflow: hidden; isolation: isolate;
          padding: clamp(24px, 5vw, 62px); border-radius: 24px;
          background: radial-gradient(ellipse at 96% 5%, #22536a, transparent 60%),
                      linear-gradient(120deg, #111f35 15%, #152f46 100%);
          border: 1px solid #2f5168; margin: 0 0 0.8rem;
        }
        .sst-hero::after {
          content: ""; position: absolute; z-index: -1; inset: 0;
          background-image: linear-gradient(#78babb14 1px, transparent 1px),
                            linear-gradient(90deg, #78babb14 1px, transparent 1px);
          background-size: 34px 34px;
          mask-image: linear-gradient(95deg, transparent 25%, black);
        }
        .sst-hero h1 { font-size: clamp(2.25rem, 6vw, 4.6rem); line-height: 1;
                       letter-spacing: -.055em; margin: 0 0 1rem; padding: 0; color: #f2f8ff; }
        .sst-hero p { color: #c1d5e6; font-size: clamp(1rem, 2vw, 1.2rem); max-width: 34rem; margin: 0 0 1.15rem; }
        .sst-hero nav { display: flex; flex-wrap: wrap; gap: .5rem 1.3rem; }
        .sst-hero a { color: #8df3d6; font-weight: 650; text-underline-offset: 4px; }
        [data-testid="stSidebar"] { border-right: 1px solid #294058; }
        [data-testid="stMetric"] { border-radius: 14px; background: #152235;
            border: 1px solid #294058; padding: 15px 18px; }
        [data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
        [data-testid="stExpander"] details { border-color: #2b435b; border-radius: 12px; }
        .sst-scenario {
          border: 1px solid #31475f; border-top: 3px solid var(--accent);
          background: #152235; border-radius: 13px; padding: 1rem 1.1rem;
        }
        .sst-scenario h3 { color: #eaf4ff; font-size: 1rem; padding: 0; margin: 0 0 .4rem; }
        .sst-scenario strong { color: var(--accent); font-size: 1.85rem; font-variant-numeric: tabular-nums; }
        .sst-scenario p { color: #b7cade; margin: .2rem 0 0; font-size: .88rem; }
        </style>
        <section class="sst-hero">
          <h1>StartupStressTest</h1>
          <p>Compare what could happen to your cash over 12 months before you commit to a launch.</p>
          <nav aria-label="Dashboard sections">
            <a href="#business-assumptions">Business assumptions</a>
            <a href="#simulation-results">Simulation results</a>
            <a href="#ask-the-advisor">Advisor</a>
          </nav>
        </section>
        """,
        unsafe_allow_html=True,
    )


def show_scenario_cards(results):
    colors = {"Worst case": "#FFABAD", "Realistic": "#9BD0FF", "Best case": "#83F1CF"}
    for column, result in zip(st.columns(len(results)), results):
        label = escape(result.name)
        color = colors.get(result.name, "#D4E4F4")
        column.markdown(
            f'<section class="sst-scenario" style="--accent:{color}">'
            f'<h3>{label}</h3><strong>{result.survival:.1%}</strong>'
            f'<p>12-month survival · {result.average_months_funded:.1f} months funded on average</p>'
            f'<p>Operating profit (12 mo) · INR {sum(result.profit):+,.0f}</p></section>',
            unsafe_allow_html=True,
        )
