from statistics import median

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engine import simulate_many_years
from macro_model import (
    MONTHS, SERIES, cost_multiplier, load_snapshot, offset_month, prepare_forecasts as build_forecasts,
)
from refresh_macro import refresh_public_snapshot


prepare_forecasts = st.cache_data(show_spinner=False)(build_forecasts)


def show_macro_forecasts(scope, saved, settings):
    with st.expander("Inflation, exchange rates, and oil forecasts", expanded=True):
        if st.button("Refresh public macro data", key=f"{scope}-refresh-macro"):
            try:
                with st.spinner("Downloading monthly CPI, USD/INR and Brent history…"):
                    refresh_public_snapshot()
                st.success("Saved the latest available monthly observations.")
            except (OSError, KeyError, TypeError, ValueError) as exc:
                st.warning(f"Refresh failed. The previous snapshot is still available. {exc}")
        try:
            snapshot = load_snapshot()
            histories, origin, forecasts, levels = prepare_forecasts(snapshot)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            st.warning(f"Macro forecasts are unavailable. {exc}")
            return None

        key = st.selectbox("Indicator", list(SERIES), format_func=lambda value: SERIES[value][0],
                           key=f"{scope}-indicator")
        horizon = st.radio("Forecast horizon (months)", [3, 6, 12], index=2, horizontal=True)
        label, unit, error_unit = SERIES[key]
        result = forecasts[key]
        history_months, _ = histories[key]
        observed_through = history_months[-1]
        dates = [offset_month(observed_through, step) for step in range(1, horizon + 1)]
        step = horizon - 1
        left, middle, right = st.columns(3)
        left.metric(f"Forecast for {dates[step]}", f"{result.estimate[step]:.2f} {unit}")
        middle.metric("Backtest mean absolute error", f"{result.mae[step]:.2f} {error_unit}")
        right.metric("Flat-level baseline error", f"{result.baseline_mae[step]:.2f} {error_unit}")

        chart = go.Figure()
        chart.add_scatter(x=dates, y=result.low[:horizon], mode="lines",
                          line={"width": 0}, hoverinfo="skip", showlegend=False)
        chart.add_scatter(x=dates, y=result.high[:horizon], mode="lines",
                          line={"width": 0}, fill="tonexty", fillcolor="rgba(41,146,229,.17)",
                          name="Historical error range")
        chart.add_scatter(x=history_months[-24:], y=result.history[-24:], name="Observed", mode="lines")
        chart.add_scatter(x=[history_months[-1], *dates], y=[result.history[-1], *result.estimate[:horizon]],
                          name="Forecast", mode="lines+markers", line={"dash": "dash"})
        chart.update_layout(yaxis_title=unit, margin={"l": 40, "r": 12, "t": 12, "b": 30}, height=340,
                            hovermode="x unified", legend={"orientation": "h", "y": -0.20})
        chart.update_xaxes(type="date")
        st.plotly_chart(chart)
        st.caption(f"Model for {label}: {result.method}. Error uses {result.origin_count} later rolling "
                   "forecasts. Shading uses the historical 10th–90th percentile errors, widened if "
                   "needed to include the estimate.")
        st.caption(f"Latest saved observation: {observed_through}. "
                   f"[{snapshot[key]['source']}]({snapshot[key]['url']})")
        with st.expander("Monthly forecast values"):
            st.dataframe(pd.DataFrame({
                "Month": dates,
                f"Forecast ({unit})": [round(value, 2) for value in result.estimate[:horizon]],
                "Lower historical-error bound": [round(value, 2) for value in result.low[:horizon]],
                "Upper historical-error bound": [round(value, 2) for value in result.high[:horizon]],
            }), hide_index=True)

        settings["compare"] = st.checkbox("Compare cash runway with the forecast",
                                          saved.get("compare", True), key=f"{scope}-macro-compare")
        if not settings["compare"]:
            return None
        if len(levels) < len(SERIES):
            st.warning("Refresh the data to compare cash runway. A series is more than 12 months behind.")
            return None
        left, middle, right = st.columns(3)
        imports = left.number_input("USD-linked share of unit cost (%)", 0, 100,
                                    saved.get("imports", 0), key=f"{scope}-macro-imports")
        fuel = middle.number_input("Oil-linked share of unit cost (%)", 0, 100,
                                   saved.get("fuel", 0), key=f"{scope}-macro-fuel")
        fixed = right.number_input("CPI-linked share of fixed costs (%)", 0, 100,
                                   saved.get("fixed", 0), key=f"{scope}-macro-fixed")
        settings.update(imports=imports, fuel=fuel, fixed=fixed)
        if imports + fuel > 100:
            st.warning("The USD-linked and oil-linked shares must add up to 100% or less.")
            return None
        st.caption("The rest of unit cost tracks CPI. USD-linked costs track USD/INR. Oil-linked costs track "
                   f"Brent converted to INR. Your entered costs are starting values for {origin}. "
                   "Indicators with earlier releases use model estimates at that date. "
                   "The cash comparison uses the following 12 months.")

    return [
        cost_multiplier(
            levels["cpi"][i] / levels["cpi"][0],
            levels["usd_inr"][i] / levels["usd_inr"][0],
            levels["brent"][i] / levels["brent"][0],
            imports / 100, fuel / 100, fixed / 100,
        )
        for i in range(1, MONTHS + 1)
    ]


def show_macro_impact(inputs, runs, baseline_survived, baseline_paths, multipliers):
    survived, paths = simulate_many_years(*inputs, runs=runs, cost_multipliers=multipliers)
    st.subheader("Cash runway with forecast costs")
    left, middle, right = st.columns(3)
    left.metric("Forecast-cost survival", f"{survived / runs:.1%}",
                f"{100 * (survived - baseline_survived) / runs:+.1f} pp vs baseline")
    final_cash = median(path[-1] for path in paths)
    baseline_cash = median(path[-1] for path in baseline_paths)
    middle.metric("Median month-12 cash (INR)", f"{final_cash:,.0f}", f"{final_cash - baseline_cash:+,.0f}")
    right.metric("Month-12 unit cost change", f"{multipliers[-1][0] - 1:+.1%}")
    chart = pd.DataFrame({
        "Flat costs": [median(values) for values in zip(*baseline_paths)],
        "Forecast costs": [median(values) for values in zip(*paths)],
    })
    chart.index.name = "Month"
    st.line_chart(chart)
    st.caption("Both scenarios use the same 1,000 demand paths and selling price. This comparison applies "
               "the central forecast and your cost shares to each path.")
