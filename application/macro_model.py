import json
from dataclasses import dataclass
from math import exp, isfinite, log
from pathlib import Path
from statistics import mean, median, quantiles


MONTHS = 12
TRAIN_MONTHS = 24
MIN_HISTORY = 60
SNAPSHOT = (Path(__file__).resolve().parents[1] / "data" / "macro_snapshot.json")
SERIES = {
    "cpi": ("India CPI inflation", "% YoY", "percentage points"),
    "usd_inr": ("USD/INR", "INR per USD", "INR per USD"),
    "brent": ("Brent crude", "USD per barrel", "USD per barrel"),
}
METHODS = ("Last observed level", "Recent trend", "Seasonal trend", "Recent average")


def offset_month(month, offset):
    year, number = (int(part) for part in month.split("-"))
    if not 1 <= number <= 12 or month != f"{year:04d}-{number:02d}":
        raise ValueError(f"Expected YYYY-MM, received {month!r}.")
    year, remainder = divmod(year * 12 + number - 1 + offset, 12)
    return f"{year:04d}-{remainder + 1:02d}"


def load_snapshot(path=SNAPSHOT):
    return json.loads(path.read_text(encoding="utf-8"))


def validated_history(snapshot):
    histories = {}
    for key, (label, _, _) in SERIES.items():
        observations = snapshot[key]["observations"]
        values = {offset_month(month, 0): float(value) for month, value in observations}
        if len(values) != len(observations) or not values:
            raise ValueError(f"{label} has duplicate or missing observations.")
        if any(not isfinite(value) or value <= 0 for value in values.values()):
            raise ValueError(f"{label} requires positive, finite monthly levels.")

        current = max(values)
        months = []
        while current in values:
            months.append(current)
            current = offset_month(current, -1)
        if len(months) < MIN_HISTORY:
            raise ValueError(f"{label} requires {MIN_HISTORY} consecutive observations through {months[0]}.")
        months.reverse()
        histories[key] = (months, [values[month] for month in months])
    return histories


def project(log_levels, method, months=MONTHS):
    last = log_levels[-1]
    recent = log_levels[-TRAIN_MONTHS:]
    if method == "Last observed level":
        return [last] * months
    if method == "Recent trend":
        monthly = median(b - a for a, b in zip(recent, recent[1:]))
        return [last + monthly * month for month in range(1, months + 1)]
    if method == "Seasonal trend":
        annual = median(b - a for a, b in zip(recent[:MONTHS], recent[MONTHS:]))
        return [recent[-MONTHS + i % MONTHS] + annual * (1 + i // MONTHS) for i in range(months)]
    average = mean(recent[-MONTHS:])
    return [last + (average - last) * min(month, MONTHS) / MONTHS for month in range(1, months + 1)]


@dataclass(frozen=True)
class Forecast:
    method: str
    origin_count: int
    levels: tuple
    history: tuple
    estimate: tuple
    low: tuple
    high: tuple
    mae: tuple
    baseline_mae: tuple


def forecast(levels, *, inflation=False, projection_months=MONTHS):
    log_levels = [log(value) for value in levels]

    def display(value, target):
        if inflation:
            return 100 * (value / levels[target - MONTHS] - 1)
        return value

    # Select candidates on older origins, with their final target before the first
    # evaluation origin. Each replay only uses the history available at that origin.
    last_origin = len(levels) - MONTHS
    evaluation_start = last_origin - 12 + 1
    selection = range(TRAIN_MONTHS, evaluation_start - MONTHS + 1)
    evaluation = range(evaluation_start, last_origin + 1)
    method = min(METHODS, key=lambda choice: mean(
        abs(estimate - actual)
        for origin in selection
        for estimate, actual in zip(project(log_levels[:origin], choice), log_levels[origin:])
    ))

    projected = tuple(exp(value) for value in project(log_levels, method, projection_months))
    estimates = projected[:MONTHS]
    history = tuple(display(value, i) for i, value in enumerate(levels) if not inflation or i >= MONTHS)
    low, high, mae, baseline_mae = [], [], [], []
    for step, level in enumerate(estimates):
        errors, baseline_errors = [], []
        for origin in evaluation:
            target = origin + step
            actual = display(levels[target], target)
            prediction = display(exp(project(log_levels[:origin], method)[step]), target)
            errors.append(actual - prediction)
            baseline_errors.append(abs(actual - display(levels[origin - 1], target)))

        estimate = display(level, len(levels) + step)
        p10, *_, p90 = quantiles(errors, n=10, method="inclusive")
        floor = -100 if inflation else 0
        low.append(max(floor, estimate + min(0, p10)))
        high.append(estimate + max(0, p90))
        mae.append(mean(map(abs, errors)))
        baseline_mae.append(mean(baseline_errors))

    return Forecast(
        method, len(evaluation), projected, history,
        tuple(display(value, len(levels) + i) for i, value in enumerate(estimates)),
        tuple(low), tuple(high), tuple(mae), tuple(baseline_mae),
    )


def prepare_forecasts(snapshot):
    histories = validated_history(snapshot)
    origin = max(months[-1] for months, _ in histories.values())
    forecasts, levels = {}, {}
    for key, (dates, values) in histories.items():
        cutoff = dates[-1]
        lag = next((step for step in range(MONTHS + 1) if offset_month(cutoff, step) == origin), None)
        result = forecast(values, inflation=key == "cpi", projection_months=MONTHS + (lag or 0))
        forecasts[key] = result
        if lag is not None:
            levels[key] = (values[-1], *result.levels)[lag:]
    return histories, origin, forecasts, levels


def cost_multiplier(cpi, fx, brent, import_share, fuel_share, fixed_cpi_share):
    if not (0 <= import_share <= 1 and 0 <= fuel_share <= 1
            and import_share + fuel_share <= 1 and 0 <= fixed_cpi_share <= 1):
        raise ValueError("Cost shares must be between 0% and 100% and variable shares must fit in 100%.")
    domestic_share = 1 - import_share - fuel_share
    return (
        domestic_share * cpi + import_share * fx + fuel_share * brent * fx,
        (1 - fixed_cpi_share) + fixed_cpi_share * cpi,
    )
