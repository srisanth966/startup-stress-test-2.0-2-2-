import json
import re
from math import isfinite
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from competitor_strategy import show_competitor_controls
from dashboard_style import show_dashboard_header
from demand_training import show_demand_training
from gemini_assumptions import draft_assumptions
from engine import simulate_cash, simulate_many_years
from business_features import (
    ollama_answer, save_business, select_business, select_ollama_model, show_market_controls, show_market_evidence,
    show_market_results, show_marketing_suggestions, show_validation,
)
from macro_panel import show_macro_forecasts, show_macro_impact
from market_model import MarketInputs
from planning import SETUP_ITEMS, apply_demand_range, estimate_budget, show_cost_estimate, show_demand_funnel
from validation_report import show_validation_report
from home_page import show_home


def show_london_inflation_scenario(inputs, runs, baseline_survived):
    forecast_file = (Path(__file__).resolve().parents[1] / "data" / "india_inflation_forecast.csv")
    if not forecast_file.is_file():
        return

    try:
        forecasts = pd.read_csv(forecast_file)
        annual_forecast = forecasts.loc[forecasts["months_ahead"] == 12]
        if len(annual_forecast) != 1:
            raise ValueError("Include one 12-month forecast row.")
        annual_rate = float(annual_forecast["forecast_yoy_pct"].iloc[0])
        if not isfinite(annual_rate) or annual_rate <= -100:
            raise ValueError("The annual forecast must be finite and above -100%.")
    except (OSError, KeyError, TypeError, ValueError) as error:
        st.warning(f"Could not read the inflation forecast. {error}")
        return

    cost_path = [
        ((1 + annual_rate / 100) ** (month / 12), 1.0)
        for month in range(1, 13)
    ]
    inflation_survived, _ = simulate_many_years(
        *inputs, runs=runs, cost_multipliers=cost_path
    )
    cost_per_order = inputs[5]
    month_12_cost = cost_per_order * cost_path[-1][0]

    st.subheader("London Strategic Edge inflation scenario")
    st.caption(
        f"{annual_rate:.2f}% annual growth applied to unit costs. "
        "Both simulations use the same demand scenarios."
    )
    st.metric(
        "12-month survival with inflation",
        f"{inflation_survived / runs:.1%}",
        f"{100 * (inflation_survived - baseline_survived) / runs:+.1f} pp vs flat costs",
    )
    st.metric("Month-12 unit cost", f"INR {month_12_cost:,.2f}")


st.set_page_config(page_title="StartupStressTest", layout="wide")
home_tab, simulator_tab = st.tabs(
    ["Home", "Simulator"], key="project_page", on_change="rerun", default="Home",
)
with home_tab:
    show_home()

with simulator_tab:
    show_dashboard_header()
    run_slot = st.container()
    summary_slot = st.container()
    st.header("Business assumptions")
    workspace, saved = select_business()
    if st.session_state.get("last_workspace") != workspace:
        st.session_state["last_workspace"] = workspace
        st.session_state.pop("gemini_draft", None)
        if saved.get("draft"):
            st.session_state["gemini_draft"] = saved["draft"]
            st.session_state["gemini_revision"] = st.session_state.get("gemini_revision", 0) + 1
        st.session_state["business_preset"] = saved.get("preset", "Cloud kitchen")
        st.session_state.pop("advisor_answers", None)
        st.session_state.pop("advisor_messages", None)

    presets = {
        "Cloud kitchen": {
            "cash": 100_000, "typical": 400, "price": 250, "variable": 120,
            "fixed": 70_000, "low": 250, "high": 750,
        },
        "Gym": {
            "cash": 150_000, "typical": 180, "price": 1_200, "variable": 150,
            "fixed": 218_000, "low": 110, "high": 300,
        },
        "Cafe": {
            "cash": 120_000, "typical": 950, "price": 180, "variable": 75,
            "fixed": 120_000, "low": 650, "high": 1_600,
        },
        "Custom startup": {
            "business_type": "Other", "cash": 100_000, "typical": 100,
            "price": 500, "variable": 150, "fixed": 30_000, "low": 50, "high": 150,
        },
    }

    idea_text = st.text_input(
        "Describe your business idea",
        value=saved.get("idea", ""),
        key=f"{workspace}-idea",
        placeholder="Example: A biryani cloud kitchen in Madurai",
    )
    idea_keywords = {
        "Cloud kitchen": {"biryani", "kitchen", "takeaway", "tiffin"},
        "Gym": {"gym", "fitness", "workout"},
        "Cafe": {"cafe", "café", "coffee", "espresso"},
    }

    if st.button("Load matching preset"):
        words = set(re.findall(r"\w+", idea_text.casefold()))
        matches = [name for name, terms in idea_keywords.items() if words & terms]

        if len(matches) == 1:
            st.session_state["business_preset"] = matches[0]
            st.success(f"Loaded the {matches[0]} demo preset. Review its assumptions below.")
        elif matches:
            st.warning("This idea matches more than one preset. Choose one below.")
        else:
            st.info("Choose Custom startup to model this idea with editable assumptions.")

    st.caption("Drafting with Gemini sends the idea text to Google.")
    if st.button("Draft assumptions with Gemini", disabled=not idea_text.strip()):
        try:
            with st.spinner("Drafting assumptions..."):
                draft = draft_assumptions(idea_text.strip())
        except (RuntimeError, ValueError) as exc:
            st.warning(f"{exc} You can load a local preset below.")
        else:
            st.session_state["gemini_draft"] = draft
            st.session_state["gemini_revision"] = st.session_state.get("gemini_revision", 0) + 1
            st.session_state["business_preset"] = "Gemini draft"

    if "gemini_draft" in st.session_state:
        presets["Gemini draft"] = st.session_state["gemini_draft"]

    preset_name = st.selectbox("Business preset", list(presets), key="business_preset")
    preset = presets[preset_name]
    is_gemini_draft = preset_name == "Gemini draft"
    input_key = (
        f"{preset_name}-{st.session_state['gemini_revision']}"
        if is_gemini_draft else preset_name
    )
    input_key = f"{workspace}::{input_key}"
    business_type = preset.get("business_type", preset_name)
    saved_inputs = saved.get("inputs", {}) if saved.get("preset") == preset_name else {}
    unit_name, sales_unit = {
        "Gym": ("membership", "paid memberships"),
        "Other": ("unit", "paid units"),
    }.get(business_type, ("order", "orders"))
    if is_gemini_draft:
        st.info("Source: Gemini draft estimates. Check and edit the values before simulating.")
    else:
        st.caption("Source: Editable demo assumptions in INR.")

    evidence, pilot_rate, competitor_price, research = show_market_evidence(
        input_key, saved.get("evidence", {}), business_type, idea_text,
    )
    show_marketing_suggestions(evidence)
    show_demand_training(input_key)
    st.subheader("Startup and operating costs")
    launch_capital = st.number_input(
        "Launch capital before setup (INR)", min_value=0, value=saved_inputs.get("cash", preset["cash"]),
        step=1_000, key=f"{input_key}-cash",
    )
    budget = show_cost_estimate(input_key, saved_inputs.get("budget", {}), preset, saved_inputs,
                                idea_text, evidence["benchmark_market"])
    if budget["enabled"]:
        setup_items = budget["setup"]
        setup_cost, budget_fixed, budget_unit = estimate_budget(setup_items, budget["operating"], budget["unit"])
    else:
        with st.expander("One-time setup costs"):
            setup_items = {
                label: st.number_input(label, min_value=0, value=saved_inputs.get("setup", {}).get(label, 0),
                                       step=1_000, key=f"{input_key}-setup-{index}")
                for index, label in enumerate(SETUP_ITEMS)
            }
        setup_cost = sum(setup_items.values())
    starting_cash = launch_capital - setup_cost
    st.metric("Cash available after setup", f"INR {starting_cash:,}")
    if starting_cash < 0:
        st.error(f"Setup requires INR {-starting_cash:,} more than your available capital.")
    demand_funnel = show_demand_funnel(input_key, saved_inputs.get("demand_funnel", {}))
    with st.expander("Estimate demand before you have sales"):
        st.caption("Enter daily sales assumptions and operating days to calculate a monthly range.")
        days, quiet, typical, busy = st.columns(4)
        operating_days = days.number_input("Operating days per month", min_value=1, max_value=31,
                                           value=20, key=f"{input_key}-estimate-days")
        quiet_daily = quiet.number_input(f"Quiet daily {sales_unit}", min_value=0, value=10,
                                         key=f"{input_key}-estimate-quiet")
        typical_daily = typical.number_input(f"Typical daily {sales_unit}", min_value=0, value=20,
                                             key=f"{input_key}-estimate-typical")
        busy_daily = busy.number_input(f"Busy daily {sales_unit}", min_value=0, value=30,
                                       key=f"{input_key}-estimate-busy")
        valid_range = quiet_daily <= typical_daily <= busy_daily
        if not valid_range:
            st.warning("Typical daily sales must fall between the quiet and busy estimates.")
        if st.button("Use these monthly demand estimates", disabled=not valid_range, key=f"{input_key}-apply-estimates"):
            apply_demand_range(input_key, [value * operating_days for value in
                                           (quiet_daily, typical_daily, busy_daily)])
    monthly_orders = st.number_input(
        f"Monthly {sales_unit}", min_value=0, value=saved_inputs.get("typical", preset["typical"]), step=10,
        key=f"{input_key}-typical",
    )
    price_per_order = st.number_input(
        f"Selling price per {unit_name} (INR)", min_value=0, value=saved_inputs.get("price", preset["price"]),
        key=f"{input_key}-price",
    )
    if budget["enabled"]:
        cost_per_order, fixed_costs = budget_unit, budget_fixed
    else:
        cost_per_order = st.number_input(
            f"Cost per {unit_name} (INR)", min_value=0, value=saved_inputs.get("variable", preset["variable"]),
            key=f"{input_key}-variable",
        )
        fixed_costs = st.number_input(
            "Monthly fixed costs (INR)", min_value=0, value=saved_inputs.get("fixed", preset["fixed"]), step=1_000,
            key=f"{input_key}-fixed",
        )

    entered_orders, entered_price = monthly_orders, price_per_order
    use_pilot, use_competitor = False, False
    if pilot_rate is not None:
        use_pilot = st.checkbox("Use pilot run rate as typical demand", saved_inputs.get("use_pilot", False),
                                key=f"{input_key}-use-pilot")
        if use_pilot:
            monthly_orders = pilot_rate
    if competitor_price is not None:
        use_competitor = st.checkbox("Use the sourced competitor median as selling price",
                                     saved_inputs.get("use_competitor", False), key=f"{input_key}-use-competitor")
        if use_competitor:
            price_per_order = round(competitor_price)
    show_validation(evidence, pilot_rate, competitor_price, monthly_orders, price_per_order, cost_per_order, entered_price)
    cash_flow, balances, shortfall_month = simulate_cash(
        starting_cash, monthly_orders, price_per_order, cost_per_order, fixed_costs
    )
    st.metric("Monthly cash flow (INR)", f"{cash_flow:,}")

    if starting_cash < 0:
        st.warning("The cash shortfall starts in month 0.")
    elif shortfall_month is None:
        st.success("Cash stays at or above zero for all 12 months.")
    else:
        st.warning(f"First cash shortfall in month {shortfall_month}.")

    base_chart = pd.DataFrame({"Cash balance (INR)": balances})
    base_chart.index.name = "Month"
    st.line_chart(base_chart)
    st.caption("Month 0 is your starting cash.")

    st.header("Monte Carlo stress test")
    low_orders = st.number_input(
        f"Quiet month {sales_unit}", min_value=0, value=saved_inputs.get("low", preset["low"]), step=10,
        key=f"{input_key}-low",
    )
    high_orders = st.number_input(
        f"Busy month {sales_unit}", min_value=0, value=saved_inputs.get("high", preset["high"]), step=10,
        key=f"{input_key}-high",
    )
    if use_pilot and not low_orders <= monthly_orders <= high_orders:
        st.caption("Adjust quiet and busy demand so that both bracket the pilot run rate.")
    st.caption(f"Typical monthly {sales_unit}: {monthly_orders}. Selling price: INR {price_per_order:,}.")

    forecast_assumption = st.session_state.get(f"{input_key}-forecast-assumption",
                                               saved_inputs.get("forecast_assumption"))
    if use_pilot or (forecast_assumption and
                     forecast_assumption["demand"] != [low_orders, monthly_orders, high_orders]):
        forecast_assumption = None
    if forecast_assumption:
        source_type = "Public sample" if forecast_assumption["is_sample"] else "Uploaded sales"
        st.caption(f"Demand source: {source_type} · {forecast_assumption['source']} · {forecast_assumption['method']}.")

    with st.expander("Review assumption sources", expanded=is_gemini_draft):
        assumptions = [
            ("Launch capital", "cash", launch_capital, "INR", "Funds available before setup"),
            ("Typical monthly volume", "typical", monthly_orders, sales_unit, "Pilot sales or bookings"),
            ("Selling price", "price", price_per_order, "INR per " + unit_name, "Actual price customers paid"),
            ("Variable cost", "variable", cost_per_order, "INR per " + unit_name, "Supplier or fulfillment costs"),
            ("Monthly fixed costs", "fixed", fixed_costs, "INR per month", "Rent, salaries, and recurring bills"),
            ("Quiet month volume", "low", low_orders, sales_unit, "Sales in a comparable slow month"),
            ("Busy month volume", "high", high_orders, sales_unit, "Sales in a comparable busy month"),
        ]

        loaded_source = "Matches Gemini draft" if is_gemini_draft else "Matches demo preset"
        audit_rows = [
            {
                "Assumption": label,
                "Current value": f"{value:,} {unit}",
                "Status": ("Itemized budget" if budget["enabled"] and field in ("fixed", "variable")
                           else "Historical forecast" if forecast_assumption and field in ("low", "typical", "high")
                           else loaded_source if value == preset[field] else "Edited assumption"),
                "Evidence to check": evidence,
            }
            for label, field, value, unit, evidence in assumptions
        ]
        st.dataframe(pd.DataFrame(audit_rows), hide_index=True)
        st.caption("Status shows estimates applied to the current values and values matching the original preset or draft.")


    saved_financing = saved_inputs.get("financing", [75_000, 12.0, 24])
    with st.expander("Financing assumptions"):
        funding_amount = st.number_input(
            "Extra funding amount (INR)", min_value=0, value=saved_financing[0], step=5_000, key=f"{input_key}-funding",
        )
        annual_interest = st.number_input(
            "Fixed annual loan interest (%)", min_value=0.0, value=saved_financing[1], step=0.5, key=f"{input_key}-interest",
        )
        loan_term = st.number_input(
            "Loan repayment term (months)", min_value=1, value=saved_financing[2], step=1, key=f"{input_key}-term",
        )

    calendar_months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    saved_season = saved_inputs.get("season", [["Jul", "Aug"], ["Oct", "Nov"], 25, 25])
    with st.expander("Seasonal demand assumptions"):
        quiet_months = st.multiselect("Quiet months", calendar_months, default=saved_season[0], key=f"{input_key}-quiet")
        busy_months = st.multiselect("Busy months", calendar_months, default=saved_season[1], key=f"{input_key}-busy")
        quiet_drop = st.slider("Demand drop in quiet months (%)", 0, 100, saved_season[2], key=f"{input_key}-quiet-drop")
        busy_gain = st.slider("Demand increase in busy months (%)", 0, 100, saved_season[3], key=f"{input_key}-busy-gain")

    saved_market = saved.get("market", {}) if saved.get("preset") == preset_name else {}
    market_config, market_cases = show_market_controls(input_key, saved_market)
    competitor_strategy = show_competitor_controls(input_key, saved_market.get("competitor_strategy", {}), evidence, research)
    if competitor_strategy.get("enabled") or "competitor_strategy" in saved_market:
        market_config["competitor_strategy"] = competitor_strategy
    macro_costs = None
    saved_macro = saved_inputs.get("macro", {})
    macro_settings = {}
    explore_macro = st.checkbox("Explore CPI, exchange rates, and oil forecasts",
                                saved_macro.get("enabled", False), key=f"{input_key}-macro")
    if explore_macro:
        macro_costs = show_macro_forecasts(input_key, saved_macro, macro_settings)
    use_macro_in_scenarios = bool(macro_costs) and st.checkbox(
        "Apply these costs to the three market scenarios", saved_macro.get("apply", False), key=f"{input_key}-use-macro"
    )
    market_inputs = MarketInputs(
        launch_capital, setup_cost, low_orders, monthly_orders, high_orders,
        price_per_order, cost_per_order, fixed_costs, market_config["marketing"],
        market_config["orders_per_thousand"], market_config["capacity"],
        market_config["competition_pct"] / 100, market_config["price_elasticity"],
    )
    current_config = {
        "preset": preset_name, "idea": idea_text, "draft": preset if is_gemini_draft else None,
        "inputs": dict(cash=launch_capital, setup=setup_items, typical=entered_orders, price=entered_price,
                       variable=cost_per_order, fixed=fixed_costs, low=low_orders, high=high_orders,
                       budget=budget, demand_funnel=demand_funnel, forecast_assumption=forecast_assumption,
                       use_pilot=use_pilot, use_competitor=use_competitor,
                       financing=[funding_amount, annual_interest, loan_term],
                       season=[quiet_months, busy_months, quiet_drop, busy_gain],
                       macro=dict(macro_settings, enabled=explore_macro, apply=use_macro_in_scenarios)),
        "evidence": evidence, "market": market_config,
    }
    market_results_key = f"{input_key}-latest-result"
    market_costs = macro_costs if use_macro_in_scenarios else None
    result_signature = json.dumps([current_config, macro_costs, use_macro_in_scenarios], sort_keys=True, allow_nan=False)
    last_run = st.session_state.get(market_results_key, {})
    has_current_run = last_run.get("signature") == result_signature
    if not has_current_run:
        st.session_state.pop("advisor_answers", None)
        st.session_state.pop("advisor_messages", None)
    if st.sidebar.button("Save this business"):
        summary = last_run["summary"] if has_current_run else None
        if summary is None and saved.get("result_signature") == result_signature:
            summary = saved.get("result")
        current_config["result"] = summary
        current_config["result_signature"] = result_signature if summary else None
        save_business(workspace, current_config)
        st.session_state["workspace_saved"] = True
        st.rerun()
    if st.session_state.pop("workspace_saved", False):
        st.sidebar.success("Saved locally.")
    with run_slot:
        clicked_run = st.button("Run 1,000 simulations", type="primary")
    with summary_slot:
        st.header("Simulation results")
        if not (clicked_run or has_current_run):
            st.caption("Run the selected business to compare outcomes.")
    if clicked_run or has_current_run:
        if not low_orders <= monthly_orders <= high_orders:
            summary_slot.error("Typical volume must be between quiet and busy month volumes.")
        else:
            with summary_slot:
                market_summary, market_action, comparison_rows, pricing = show_market_results(
                    market_inputs, market_cases, market_costs, competitor_strategy,
                    competitor_price=competitor_price,
                )
                show_validation_report(current_config, market_inputs, comparison_rows, market_action, pricing)
            st.session_state[market_results_key] = {"summary": market_summary, "signature": result_signature}
            if starting_cash < 0:
                st.info("Increase launch capital or reduce setup costs to run the base-case cash comparison.")
                st.stop()
            runs = 1_000
            simulation_inputs = (
                starting_cash, low_orders, monthly_orders, high_orders,
                price_per_order, cost_per_order, fixed_costs,
            )
            survived, cash_paths = simulate_many_years(*simulation_inputs, runs=runs)

            with summary_slot:
                st.metric("12-month simulated survival rate", f"{survived / runs:.1%}")
                st.caption(f"{survived:,} of {runs:,} years finished without a cash shortfall.")

            cash_quantiles = pd.DataFrame(cash_paths).quantile([0.10, 0.50, 0.90]).T
            cash_quantiles.columns = ["P10", "P50 median", "P90"]
            cash_quantiles["Cash shortfall threshold"] = 0
            cash_quantiles.index.name = "Month"

            st.header("Cash stress test")
            st.subheader("Projected cash balance by month")
            st.line_chart(cash_quantiles)
            st.caption("Balances after a shortfall show the funding gap if operations continue.")
            show_london_inflation_scenario(simulation_inputs, runs, survived)
            if macro_costs is not None:
                show_macro_impact(simulation_inputs, runs, survived, cash_paths, macro_costs)
            st.subheader("Starting cash for 90% simulated survival")

            extra_cash_by_run = sorted(
                max(0, -min(path)) for path in cash_paths
            )
            target_runs = (90 * len(extra_cash_by_run) + 99) // 100
            extra_cash = extra_cash_by_run[target_runs - 1]
            total_starting_cash = starting_cash + extra_cash

            st.metric("Additional starting cash (INR)", f"{extra_cash:,}")
            st.write(f"Total starting cash for this target: INR {total_starting_cash:,}.")
            if setup_cost:
                st.write(f"Total launch capital including setup costs: INR {total_starting_cash + setup_cost:,}.")
            st.caption("The estimate uses the same demand and cost assumptions as the chart.")

            st.subheader("Compare business actions")

            scenarios = [
                ("Raise selling price by 8%", starting_cash,
                 round(price_per_order * 1.08), cost_per_order, fixed_costs),
                (f"Cut cost per {unit_name} by 10%", starting_cash,
                 price_per_order, round(cost_per_order * 0.90), fixed_costs),
                ("Cut monthly fixed costs by 10%", starting_cash,
                 price_per_order, cost_per_order, round(fixed_costs * 0.90)),
                ("Add INR 2,00,000 in starting cash", starting_cash + 200_000,
                 price_per_order, cost_per_order, fixed_costs),
            ]

            comparisons = []
            for action, scenario_cash, scenario_price, scenario_cost, scenario_fixed in scenarios:
                scenario_survived, _ = simulate_many_years(
                    scenario_cash, low_orders, monthly_orders, high_orders,
                    scenario_price, scenario_cost, scenario_fixed, runs=runs,
                )
                comparisons.append((action, scenario_survived))

            comparisons.sort(key=lambda row: row[1], reverse=True)
            table_rows = [
                {
                    "Action": action,
                    "12-month survival": f"{count / runs:.1%}",
                    "Change vs current plan": f"{100 * (count - survived) / runs:+.1f} pp",
                }
                for action, count in comparisons
            ]
            st.dataframe(pd.DataFrame(table_rows), hide_index=True)
            st.caption("pp means percentage points. Each action is tested on its own with the same order scenarios.")
            st.caption("The price test assumes order volumes stay the same after the price change.")

            st.subheader("When and why cash runs short")

            first_shortfalls = [0] * 12
            for path in cash_paths:
                for month, balance in enumerate(path[1:], start=1):
                    if balance < 0:
                        first_shortfalls[month - 1] += 1
                        break

            failed_runs = sum(first_shortfalls)
            st.metric("Runs with a cash shortfall", f"{failed_runs:,} of {runs:,}")

            if failed_runs:
                shortfall_chart = pd.DataFrame(
                    {"First shortfalls": first_shortfalls},
                    index=pd.Index(range(1, 13), name="Month"),
                )
                peak_month = int(shortfall_chart["First shortfalls"].idxmax())
                peak_count = first_shortfalls[peak_month - 1]
                st.write(f"Most common first shortfall: month {peak_month} ({peak_count} runs).")
                st.bar_chart(shortfall_chart, x_label="Month", y_label="Simulation runs")
            else:
                st.success("All simulated years stayed at or above zero cash.")

            unit_margin = price_per_order - cost_per_order
            if unit_margin > 0:
                break_even_orders = (fixed_costs + unit_margin - 1) // unit_margin
                st.metric(f"Monthly break-even {sales_unit}", f"{break_even_orders:,}")
                st.caption("This is the minimum order count that covers one month's operating costs.")
            elif unit_margin == 0:
                if fixed_costs == 0:
                    st.info("Monthly operating cash flow is zero at any order volume.")
                else:
                    st.warning("Each order contributes zero toward monthly fixed costs.")
            else:
                st.warning("Each order loses money before fixed costs, so extra sales deepen the loss.")


            st.subheader("Sensitivity analysis")

            baseline_inputs = {
                "starting_cash": starting_cash,
                "low_orders": low_orders,
                "typical_orders": monthly_orders,
                "high_orders": high_orders,
                "price_per_order": price_per_order,
                "cost_per_order": cost_per_order,
                "monthly_fixed_costs": fixed_costs,
            }
            inputs_to_test = {
                "Monthly demand": ("low_orders", "typical_orders", "high_orders"),
                "Selling price": ("price_per_order",),
                "Variable cost": ("cost_per_order",),
                "Fixed costs": ("monthly_fixed_costs",),
                "Starting cash": ("starting_cash",),
            }

            sensitivity_rows = []
            for label, keys in inputs_to_test.items():
                changes = []
                for factor in (0.8, 1.2):
                    scenario = baseline_inputs.copy()
                    for key in keys:
                        scenario[key] = round(scenario[key] * factor)

                    scenario_survived, _ = simulate_many_years(**scenario, runs=runs)
                    changes.append(scenario_survived - survived)

                sensitivity_rows.append({
                    "Assumption": label,
                    "-20% input": 100 * changes[0] / runs,
                    "+20% input": 100 * changes[1] / runs,
                    "Spread": abs(changes[1] - changes[0]),
                })

            sensitivity = (
                pd.DataFrame(sensitivity_rows)
                .sort_values("Spread", ascending=False)
                .set_index("Assumption")
            )
            max_spread = sensitivity["Spread"].iloc[0]
            largest = ", ".join(sensitivity.index[sensitivity["Spread"] == max_spread])
            st.write(
                f"Largest effect: {largest} "
                f"({100 * max_spread / runs:.1f} percentage points between the two tests)."
            )
            st.bar_chart(
                sensitivity[["-20% input", "+20% input"]],
                horizontal=True,
                stack=False,
                x_label="Change in survival (percentage points)",
            )
            st.caption("Each test changes one assumption. Demand shifts quiet, typical, and busy volumes together.")

            st.subheader("Business verdict")

            meets_target = survived * 100 >= runs * 90
            typical_month_covers_costs = cash_flow >= 0

            if meets_target and typical_month_covers_costs:
                st.success("GO TO VALIDATION: The scenario meets both checks.")
            elif not meets_target and not typical_month_covers_costs:
                st.error("HOLD: The scenario misses the survival target and loses cash in a typical month.")
            else:
                st.warning("PIVOT: The scenario meets one of the two checks.")

            st.write(f"Survival check: {survived / runs:.1%} of years survived against a 90% target.")
            st.write(f"Operating check: typical monthly cash flow is INR {cash_flow:+,}.")
            st.write(f"Extra cash to reach the survival target: INR {extra_cash:,}.")

            st.markdown("**Pre-mortem**")
            if failed_runs:
                st.write(
                    f"Month {peak_month} was the most common first shortfall. "
                    f"It occurred in {peak_count} of {runs:,} simulated years."
                )
            else:
                st.write("All simulated years covered each month's cash needs.")

            st.write(f"Validate these assumptions first: {largest}.")
            st.caption("This verdict uses the scenario inputs and the two checks shown above.")

            st.subheader("Compare financing options")

            monthly_rate = annual_interest / 1_200
            if monthly_rate:
                monthly_payment = funding_amount * monthly_rate / (
                    1 - (1 + monthly_rate) ** (-loan_term)
                )
            else:
                monthly_payment = funding_amount / loan_term

            owner_survived = sum(min(path) + funding_amount >= 0 for path in cash_paths)
            loan_survived = sum(
                min(
                    cash + funding_amount - monthly_payment * min(month, loan_term)
                    for month, cash in enumerate(path)
                ) >= 0
                for path in cash_paths
            )

            financing = pd.DataFrame([
                {"Funding option": "Current plan", "12-month survival": f"{survived / runs:.1%}"},
                {"Funding option": "Add owner cash", "12-month survival": f"{owner_survived / runs:.1%}"},
                {"Funding option": "Borrow the same amount", "12-month survival": f"{loan_survived / runs:.1%}"},
            ])
            st.dataframe(financing, hide_index=True)
            st.metric("Monthly loan payment (INR)", f"{monthly_payment:,.2f}")

            remaining_principal = funding_amount
            for _ in range(min(12, loan_term)):
                remaining_principal = max(0.0, remaining_principal * (1 + monthly_rate) - monthly_payment)
            st.write(f"Loan principal remaining after month 12: INR {remaining_principal:,.2f}.")
            st.caption("Funding arrives in month 0. Loan payments start in month 1. The model uses a fixed rate and excludes fees.")

            st.subheader("Seasonal demand comparison")

            if set(quiet_months) & set(busy_months):
                st.warning("Choose each month as either quiet or busy to run this comparison.")
            else:
                changes = [
                    -quiet_drop if month in quiet_months else busy_gain if month in busy_months else 0
                    for month in calendar_months
                ]
                multipliers = [1 + change / 100 for change in changes]
                seasonal_survived, _ = simulate_many_years(
                    starting_cash, low_orders, monthly_orders, high_orders,
                    price_per_order, cost_per_order, fixed_costs, runs=runs,
                    demand_multipliers=multipliers,
                )

                st.metric(
                    "Survival with seasonal demand",
                    f"{seasonal_survived / runs:.1%}",
                    f"{100 * (seasonal_survived - survived) / runs:+.1f} percentage points",
                )
                season_chart = pd.DataFrame(
                    {"Demand change (%)": changes},
                    index=pd.Index(range(1, 13), name="Calendar month"),
                )
                st.bar_chart(season_chart, y_label="Change in demand (%)")
                st.caption("Month 1 is January. The comparison uses the same random demand draws as the baseline.")

            st.subheader("Viability score breakdown")

            typical_revenue = monthly_orders * price_per_order
            operating_margin = cash_flow / typical_revenue if typical_revenue else 0.0
            average_months_funded = (
                12 * survived
                + sum((month - 1) * count for month, count in enumerate(first_shortfalls, start=1))
            ) / runs

            survival_points = round(50 * survived / runs, 1)
            profit_points = round(30 * min(1.0, max(0.0, operating_margin / 0.10)), 1)
            runway_points = round(20 * average_months_funded / 12, 1)
            viability_score = round(survival_points + profit_points + runway_points, 1)

            st.metric("Baseline viability score", f"{viability_score:.1f} / 100")
            score_chart = go.Figure(go.Waterfall(
                x=["Survival", "Profitability", "Cash runway", "Total"],
                y=[survival_points, profit_points, runway_points, 0],
                measure=["relative", "relative", "relative", "total"],
                text=[f"{value:.1f}" for value in (
                    survival_points, profit_points, runway_points, viability_score
                )],
                textposition="outside",
                increasing={"marker": {"color": "#007E80"}},
                totals={"marker": {"color": "#1C3557"}},
            ))
            score_chart.update_layout(
                showlegend=False, yaxis_title="Points", yaxis_range=[0, 110],
                margin={"l": 45, "r": 20, "t": 20, "b": 45},
            )
            st.plotly_chart(score_chart)
            st.caption(
                "Demo weights: 50 points for 12-month survival, 30 for typical operating margin "
                "up to a 10% target, and 20 for average full months funded."
            )

            best_action = table_rows[0]
            best_operating_action = next(
                row for row in table_rows if not row["Action"].startswith("Add INR")
            )
            advisor_answers = {
                "market": market_action,
                "survival": f"{survived:,} of {runs:,} simulated years avoided a shortfall "
                            f"({survived / runs:.1%}).",
                "funding": f"The 90% target needs INR {extra_cash:,} in additional starting cash. "
                           f"That brings total starting cash to INR {total_starting_cash:,}.",
                "loan": f"Current plan: {survived / runs:.1%}. Owner cash: {owner_survived / runs:.1%}. "
                        f"Loan: {loan_survived / runs:.1%}, with INR {monthly_payment:,.2f} in monthly payments.",
                "shortfall": (
                    f"{failed_runs:,} runs hit a shortfall. The most common first shortfall "
                    f"was month {peak_month}, in {peak_count} runs."
                    if failed_runs else "All simulated years avoided a cash shortfall."
                ),
                "break_even": (
                    f"You need {break_even_orders:,} {sales_unit} per month to cover operating costs. "
                    f"A typical month has {monthly_orders:,}."
                    if unit_margin > 0
                    else f"The contribution per {unit_name} is INR {unit_margin:,}. "
                         "Check the operating breakdown before using an order-volume target."
                ),
                "actions": f"Highest survival among the tested actions: {best_action['Action']} "
                           f"({best_action['12-month survival']}). Best tested operating change: "
                           f"{best_operating_action['Action']} ({best_operating_action['12-month survival']}).",
                "score": f"The baseline score is {viability_score:.1f}/100. "
                         f"Survival contributed {survival_points:.1f}, profitability {profit_points:.1f}, "
                         f"and cash runway {runway_points:.1f}.",
            }
            if st.session_state.get("advisor_answers") != advisor_answers:
                st.session_state["advisor_answers"] = advisor_answers
                st.session_state["advisor_messages"] = []


    def advisor_topic(question, use_gemini):
        terms = {
            "market": {"market", "competitor", "marketing", "capacity", "bottleneck"},
            "break_even": {"break", "breakeven", "orders", "memberships"},
            "loan": {"loan", "borrow", "borrowing", "emi", "repayment", "debt"},
            "shortfall": {"shortfall", "month", "fail", "fails", "runway"},
            "funding": {"funding", "capital", "cash", "90"},
            "actions": {"improve", "change", "increase", "action", "better"},
            "score": {"score", "viability"},
            "survival": {"survival", "survive", "chance", "risk"},
        }
        words = set(re.findall(r"\w+", question.casefold()))
        local_topic = next((topic for topic, keys in terms.items() if words & keys), "")
        if not use_gemini:
            return local_topic

        import os

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return local_topic

        try:
            from google import genai
            from gemini_assumptions import DEFAULT_MODEL

            with genai.Client(api_key=api_key, http_options={"timeout": 15_000}) as client:
                result = client.interactions.create(
                    model=os.getenv("GEMINI_MODEL") or DEFAULT_MODEL,
                    input=(
                        "Classify the question. Return exactly one ID from: "
                        + ", ".join(terms)
                        + ", unknown. Question: "
                        + question
                    ),
                    store=False,
                )
            chosen_topic = (result.output_text or "").strip().lower()
            return chosen_topic if chosen_topic in terms else local_topic
        except Exception:
            return local_topic


    @st.fragment
    def show_advisor():
        st.subheader("Ask the advisor")
        answers = st.session_state.get("advisor_answers")
        if not answers:
            st.info("Run the simulation to start the chat.")
            return

        st.caption("Answers use your last completed simulation. Run again after changing inputs.")
        provider = st.radio("Advisor mode", ["Built-in", "Ollama", "Gemini"], horizontal=True,
                            help="Gemini sends question text to Google. Ollama uses the local server.")
        local_model = None
        if provider == "Ollama":
            local_model = select_ollama_model("Installed Ollama model", "advisor-model")
            if local_model is None:
                st.caption("Questions still get built-in answers while Ollama is unavailable.")
        messages = st.session_state["advisor_messages"]
        for role, message in messages:
            with st.chat_message(role):
                st.write(message)

        with st.container():
            question = st.chat_input("Ask about funding, break-even, loans, or survival")
        if question:
            topic = advisor_topic(question, provider == "Gemini")
            answer = answers.get(
                topic,
                "Ask about survival, funding, loans, the first shortfall, break-even, actions, or the score.",
            )
            if provider == "Ollama" and local_model:
                facts = {
                    "base_simulation": answers,
                    "realistic_scenario": st.session_state.get(market_results_key, {}).get("summary"),
                }
                try:
                    with st.spinner(f"Running {local_model} locally…"):
                        local_answer = ollama_answer(local_model, question, facts)
                    answer = f"**Ollama · {local_model}**\n\n{local_answer}"
                except (OSError, KeyError, TypeError, ValueError) as error:
                    st.warning(f"Local model unavailable. Showing the built-in answer. {error}")
            if provider == "Ollama" and not answer.startswith("**Ollama · "):
                answer = f"**Built-in advisor**\n\n{answer}"
            messages.extend([("user", question), ("assistant", answer)])
            with st.chat_message("user"):
                st.write(question)
            with st.chat_message("assistant"):
                st.write(answer)


    show_advisor()
