import csv
from io import StringIO

import streamlit as st


def show_validation_report(config, market_inputs, results, action, pricing):
    business = config["idea"].strip() or config["evidence"]["name"]
    evidence = config["evidence"]
    columns = results[0].keys()
    lines = [
        "# StartupStressTest decision brief", "",
        f"Business: {business}", f"Market: {evidence['benchmark_market'] or 'Unspecified'}",
        f"Target customers for research: {evidence['search_customer'] or 'Unspecified'}", "",
        "## Simulation inputs", "",
        f"- Launch capital: INR {market_inputs.cash:,}",
        f"- Setup costs: INR {market_inputs.setup:,}",
        f"- Fixed operating costs per month: INR {market_inputs.fixed_cost:,}",
        f"- Variable cost per unit: INR {market_inputs.unit_cost:,}",
        f"- Selling price per unit: INR {market_inputs.price:,}",
        f"- Quiet, typical, and busy monthly sales inputs: {market_inputs.low:,}, {market_inputs.typical:,}, {market_inputs.high:,}",
        f"- Monthly marketing: INR {market_inputs.marketing:,}",
        f"- Demand lost to competitor activity: {market_inputs.competition_loss:.1%}",
        "", "## Scenario results", "",
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in results:
        lines.append("| " + " | ".join("—" if row[col] is None else str(row[col]) for col in columns) + " |")
    lines.extend(["", "## What to test next", "", f"- {action}"])
    if pricing:
        lines.append(f"- Price to test in a pilot: INR {pricing['Price (INR)']:,.2f}. "
                     f"Simulated 12-month survival: {pricing['12-month survival (%)']:.1f}%.")
    rival = config["market"].get("competitor_strategy", {})
    if rival.get("enabled"):
        lines.append(f"- Rival stress test: {rival['name'] or 'Competitor'}, {rival['move']} "
                     f"in month {rival['start']} for {rival['duration']} month(s), "
                     f"assuming {rival['loss']} percentage points of additional demand loss.")
    lines.extend(["", "## Evidence and assumptions", ""])
    if evidence.get("pilot_source"):
        lines.append(f"- Pilot source: {evidence['pilot_source']}")
    forecast = config["inputs"].get("forecast_assumption")
    if forecast:
        source_type = "public sample" if forecast["is_sample"] else "uploaded sales"
        lines.append(f"- Demand forecast: {forecast['source']} ({source_type}), {forecast['method']}. "
                     f"Daily forecast period: {forecast['start']} through {forecast['end']}. "
                     "The simulator uses a 30-day equivalent and the held-out error to set the demand range.")
    budget = config["inputs"].get("budget", {})
    if budget.get("enabled") and budget.get("source"):
        lines.append(f"- Budget notes: {budget['source']}")
    if rival.get("enabled") and rival.get("source"):
        lines.append(f"- Competitor scenario source: {rival['source']}")
    if config["inputs"].get("demand_funnel", {}).get("source"):
        lines.append(f"- Demand notes: {config['inputs']['demand_funnel']['source']}")
    lines.extend(f"- {row['Competitor']}: {row['Source']}" for row in evidence["competitors"]
                 if row.get("Competitor") and row.get("Source"))
    lines.extend(["", "The results describe 1,000 simulated paths per case under the inputs shown. "
                  "Review demand, costs, and pricing against current evidence before relying on them."])
    with st.expander("Export decision brief"):
        st.download_button("Download decision brief", "\n".join(lines), "startup-decision-brief.md", "text/markdown")
        output = StringIO()
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
        st.download_button("Download scenario comparison", output.getvalue(), "startup-scenarios.csv", "text/csv")
