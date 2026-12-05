"""Fit a daily demand model and evaluate it on a later, untouched period."""

import json
from math import floor
from pathlib import Path

import numpy as np
import pandas as pd


DEMO_DATA = (Path(__file__).resolve().parents[1] / "data" / "demand_samples.json")
SAMPLE_SOURCES = {
    "UK online retail": "https://archive.ics.uci.edu/dataset/352/online+retail",
    "Seoul bike rentals": "https://archive.ics.uci.edu/dataset/560/seoul+bike+sharing+demand",
    "Capital Bikeshare rentals": "https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset",
}


def features(history, day):
    return [history[-1], history[-7], np.mean(history[-7:]), np.mean(history[-28:]),
            *(float(day.day_of_week == weekday) for weekday in range(7))]


def score(actual, predicted):
    absolute_error = np.abs(np.subtract(actual, predicted))
    actual_volume = sum(actual)
    return {"mae": float(absolute_error.mean()),
            "wape": float(absolute_error.sum() / actual_volume) if actual_volume else None}


def fit_demand(rows, *, horizon=28):
    frame = pd.DataFrame(rows, columns=["date", "quantity"])
    frame["date"] = pd.to_datetime(frame["date"], format="%Y-%m-%d", errors="raise")
    frame["quantity"] = pd.to_numeric(frame["quantity"], errors="raise")
    if not np.isfinite(frame["quantity"]).all() or (frame["quantity"] < 0).any():
        raise ValueError("Use finite, nonnegative daily quantities.")
    daily = frame.groupby("date").quantity.sum().sort_index()
    if len(daily) < 84:
        raise ValueError("Supply at least 84 daily observations.")
    if (daily.index[-1] - daily.index[0]).days + 1 != len(daily):
        raise ValueError("Include every calendar day, with explicit zeros for days without sales.")
    values = daily.to_numpy(dtype=float)
    cutoff = int(len(values) * 0.8)
    design = np.array([features(values[:index], daily.index[index]) for index in range(28, len(values))])
    target = values[28:]

    def fit(training, actual):
        center, scale = training.mean(axis=0), training.std(axis=0)
        scale[scale == 0] = 1
        normalized = (training - center) / scale
        penalty = 2.0 * np.eye(normalized.shape[1])
        weights = np.linalg.solve(normalized.T @ normalized + penalty, normalized.T @ (actual - actual.mean()))
        return lambda data: np.maximum(0, (np.asarray(data) - center) / scale @ weights + actual.mean())

    validation = int(len(values) * 0.65)
    provisional = fit(design[:validation - 28], target[:validation - 28])
    validation_actual = values[validation:cutoff]
    ridge_error = score(validation_actual, provisional(design[validation - 28:cutoff - 28]))["mae"]
    weekly_error = score(validation_actual, values[validation - 7:cutoff - 7])["mae"]
    method = "Ridge with recent sales and weekday" if ridge_error <= weekly_error else "Same weekday last week"
    predict = fit(design[:cutoff - 28], target[:cutoff - 28])
    actual = values[cutoff:]
    model = score(actual, predict(design[cutoff - 28:]))
    baseline = score(actual, values[cutoff - 7:-7])
    # Refit on all available history only after recording the held-out scores.
    predict = fit(design, target)
    history = list(values)
    future = []
    for offset in range(1, horizon + 1):
        day = daily.index[-1] + pd.Timedelta(days=offset)
        next_day = predict(features(history, day)) if method.startswith("Ridge") else history[-7]
        history.append(float(next_day))
        future.append({"Date": day.date().isoformat(), "Forecast": round(float(next_day), 2)})
    return {"training_days": cutoff, "test_days": len(actual),
            "test_start": daily.index[cutoff].date().isoformat(), "test_end": daily.index[-1].date().isoformat(),
            "ridge": model, "baseline": baseline, "method": method, "forecast": future}


def monthly_demand_range(result):
    daily = [row["Forecast"] for row in result["forecast"]]
    typical = sum(daily) / len(daily) * 30
    score_key = "ridge" if result["method"].startswith("Ridge") else "baseline"
    allowance = result[score_key]["mae"] * 30
    return [floor(max(0, value) + 0.5)
            for value in (typical - allowance, typical, typical + allowance)]


def show_demand_training(key):
    import streamlit as st
    from planning import apply_demand_range
    with st.expander("Train and backtest a demand forecast"):
        samples = json.loads(DEMO_DATA.read_text(encoding="utf-8")) if DEMO_DATA.is_file() else {}
        name = st.selectbox("Demand training data", ["Upload daily sales", *samples],
                            key=f"{key}-forecast-data")
        source = name
        if name in samples:
            rows = samples[name]
            st.caption("Public example data. Results describe this sample business.")
            st.markdown(f"[Dataset source]({SAMPLE_SOURCES[name]})")
        else:
            st.caption("Upload date,quantity CSV with at least 84 consecutive days. Include days with zero sales.")
            upload = st.file_uploader("Daily sales for training", type="csv", key=f"{key}-forecast-upload")
            if upload is not None:
                source = upload.name
                from market_research import parse_sales
                try:
                    records, errors = parse_sales(upload.getvalue().decode("utf-8-sig"))
                except (ValueError, UnicodeError) as exc:
                    st.warning(str(exc))
                    return
                if errors:
                    st.warning("Correct the CSV before training. " + " ".join(errors[:3]))
                    return
                rows = [[record["Date"], record["Quantity"]] for record in records]
            else:
                rows = []
        if not rows:
            return
        # Cache by the full dataset, so edits or switches cannot reuse unrelated results.
        train = st.cache_data(show_spinner=False)(fit_demand)
        try:
            result = train(rows)
        except ValueError as exc:
            st.warning(str(exc))
            return
        st.caption(f"One-day-ahead backtest on {result['test_days']} held-out days, "
                   f"{result['test_start']} through {result['test_end']}. Each prediction uses earlier actual sales.")
        left, right = st.columns(2)
        left.metric("Trained model MAE (units/day)", f"{result['ridge']['mae']:,.2f}")
        right.metric("Weekly baseline MAE (units/day)", f"{result['baseline']['mae']:,.2f}")
        ridge_wape, baseline_wape = result["ridge"]["wape"], result["baseline"]["wape"]
        if ridge_wape is not None:
            left.metric("Trained model WAPE", f"{ridge_wape:.1%}")
            right.metric("Weekly baseline WAPE", f"{baseline_wape:.1%}")
            st.caption("WAPE divides total absolute error by total actual demand. Lower is better.")
        st.write(f"28-day projection uses {result['method']}.")
        frame = pd.DataFrame(result["forecast"])
        st.line_chart(frame, x="Date", y="Forecast")
        st.download_button("Download demand forecast", frame.to_csv(index=False), "demand_forecast.csv", "text/csv")
        demand = monthly_demand_range(result)
        attrs = {"source": source, "method": result["method"], "demand": demand,
                 "is_sample": name in samples,
                 "start": result["forecast"][0]["Date"], "end": result["forecast"][-1]["Date"]}
        st.write(f"**30-day planning estimate:** quiet {demand[0]:,} · typical {demand[1]:,} · busy {demand[2]:,}.")
        st.caption("Typical uses the average daily forecast × 30. Quiet and busy subtract or add "
                   "the selected model's held-out daily mean absolute error × 30. These are planning scenarios.")
        if attrs["is_sample"]:
            st.caption("These values come from a public sample. Applying them is for demonstration.")
        st.button("Apply forecast to simulation", key=f"{key}-apply-forecast",
                  on_click=apply_demand_range, args=(key, demand, attrs))
