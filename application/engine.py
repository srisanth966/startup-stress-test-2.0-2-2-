from math import isfinite
from random import Random


def simulate_cash(
    starting_cash, monthly_orders, price_per_order, cost_per_order,
    monthly_fixed_costs, months=12,
):
    monthly_cash_flow = (
        monthly_orders * (price_per_order - cost_per_order) - monthly_fixed_costs
    )
    balances = [starting_cash]

    for month in range(1, months + 1):
        balances.append(balances[-1] + monthly_cash_flow)
        if balances[-1] < 0:
            return monthly_cash_flow, balances, month

    return monthly_cash_flow, balances, None


def demand_paths(low_orders, typical_orders, high_orders, runs, demand_multipliers=None):
    if not 0 <= low_orders <= typical_orders <= high_orders:
        raise ValueError("Orders must follow low <= typical <= high.")
    if demand_multipliers is None:
        demand_multipliers = [1] * 12
    if len(demand_multipliers) != 12 or any(value < 0 for value in demand_multipliers):
        raise ValueError("Supply 12 nonnegative monthly demand multipliers.")
    rng = Random(42)
    for _ in range(runs):
        yield [
            round(rng.triangular(low_orders, high_orders, typical_orders) * multiplier)
            for multiplier in demand_multipliers
        ]


def simulate_many_years(
    starting_cash, low_orders, typical_orders, high_orders,
    price_per_order, cost_per_order, monthly_fixed_costs, runs=1_000,
    demand_multipliers=None, *, cost_multipliers=None,
):
    if cost_multipliers is None:
        cost_multipliers = [(1, 1)] * 12
    if len(cost_multipliers) != 12 or any(
        not isfinite(variable) or not isfinite(fixed) or variable < 0 or fixed < 0
        for variable, fixed in cost_multipliers
    ):
        raise ValueError("Supply 12 pairs of nonnegative, finite cost multipliers.")

    monthly_costs = [
        (price_per_order - cost_per_order * variable, monthly_fixed_costs * fixed)
        for variable, fixed in cost_multipliers
    ]
    survived = 0
    cash_paths = []

    for orders_by_month in demand_paths(
        low_orders, typical_orders, high_orders, runs, demand_multipliers,
    ):
        balances = [starting_cash]
        for orders, (contribution_per_order, fixed_cost) in zip(orders_by_month, monthly_costs):
            cash_flow = orders * contribution_per_order - fixed_cost
            balances.append(balances[-1] + cash_flow)

        if min(balances) >= 0:
            survived += 1
        cash_paths.append(balances)

    return survived, cash_paths
