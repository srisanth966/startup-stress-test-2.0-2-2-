import json
import math
import urllib.parse
import urllib.request
from dataclasses import replace
from pathlib import Path
from statistics import quantiles
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from engine import simulate_many_years
from macro_model import cost_multiplier, load_snapshot, prepare_forecasts
from market_model import DEFAULT_SCENARIOS, CompetitorEvent, MarketInputs, run_market_case
from market_research import analyze_market_research
from ollama_research import live_search_provider, research_competitors

app = FastAPI(title="StartupStressTest API", version="2.0")

# ---------------------------------------------------------------------------
# 1. Monte Carlo Simulation & Scenarios
# ---------------------------------------------------------------------------

class CompetitorScenario(BaseModel):
    name: str = Field(max_length=200)
    move: str = Field(max_length=100)
    start: int = Field(4, ge=1, le=12)
    duration: int = Field(3, ge=1, le=12)
    loss: float = Field(15, ge=0, le=100)


class SimulationRequest(BaseModel):
    competitor_scenario: CompetitorScenario | None = None
    cash: int = Field(100_000, ge=0)
    setup: int = Field(0, ge=0)
    low: int = Field(220, ge=0)
    typical: int = Field(320, ge=0)
    high: int = Field(450, ge=0)
    price: float = Field(220.0, gt=0)
    unit_cost: float = Field(120.0, ge=0)
    fixed_cost: float = Field(38_000.0, ge=0)
    marketing: float = Field(0.0, ge=0)
    orders_per_thousand: float = Field(0.0, ge=0)
    capacity: int = Field(0, ge=0)
    competition_loss: float = Field(0.0, ge=0.0, le=1.0)
    price_elasticity: float = Field(1.0, ge=0.0, le=5.0)
    runs: int = Field(1_000, ge=100, le=5_000)
    target_survival: float = Field(0.90, ge=0.5, le=0.99)
    import_share: float = Field(0.15, ge=0.0, le=1.0)
    fuel_share: float = Field(0.15, ge=0.0, le=1.0)
    fixed_cpi_share: float = Field(0.60, ge=0.0, le=1.0)


def get_macro_cost_multipliers(import_share: float, fuel_share: float, fixed_cpi_share: float):
    try:
        snapshot = load_snapshot()
        _, _, _, levels = prepare_forecasts(snapshot)
        cpi_0, fx_0, brent_0 = levels["cpi"][0], levels["usd_inr"][0], levels["brent"][0]
        return [
            cost_multiplier(
                levels["cpi"][m] / cpi_0,
                levels["usd_inr"][m] / fx_0,
                levels["brent"][m] / brent_0,
                import_share,
                fuel_share,
                fixed_cpi_share,
            )
            for m in range(1, 13)
        ]
    except Exception:
        return None


def compute_fan_bands(cash_paths: list[list[float]]):
    bands = []
    for month in range(13):
        values = sorted(path[month] for path in cash_paths)
        if len(values) >= 10:
            qs = quantiles(values, n=10, method="inclusive")
            p10, p50, p90 = qs[0], qs[4], qs[8]
        else:
            p10 = p50 = p90 = values[len(values) // 2]
        bands.append({
            "month": month,
            "p10": round(p10),
            "p50": round(p50),
            "p90": round(p90),
        })
    return bands


def estimate_extra_cash_for_target(cash_paths: list[list[float]], target_survival: float) -> int:
    shortfalls = sorted(max(0.0, -min(path)) for path in cash_paths)
    idx = min(len(shortfalls) - 1, math.ceil(len(shortfalls) * target_survival) - 1)
    return math.ceil(shortfalls[idx])


@app.post("/api/simulate")
def run_simulation(req: SimulationRequest):
    if not (0 <= req.low <= req.typical <= req.high):
        raise HTTPException(status_code=400, detail="Demand must satisfy low <= typical <= high.")

    if req.competitor_scenario and req.competitor_scenario.start + req.competitor_scenario.duration > 13:
        raise HTTPException(status_code=400, detail="The competitor event must end by month 12.")
    opening_cash = req.cash - req.setup
    macro_costs = get_macro_cost_multipliers(req.import_share, req.fuel_share, req.fixed_cpi_share)

    base_survived, base_paths = simulate_many_years(
        opening_cash, req.low, req.typical, req.high,
        req.price, req.unit_cost, req.fixed_cost, runs=req.runs,
    )
    inf_survived, inf_paths = simulate_many_years(
        opening_cash, req.low, req.typical, req.high,
        req.price, req.unit_cost, req.fixed_cost, runs=req.runs,
        cost_multipliers=macro_costs,
    )

    base_survival_pct = round(100 * base_survived / req.runs, 1)
    inf_survival_pct = round(100 * inf_survived / req.runs, 1)
    extra_cash_needed = estimate_extra_cash_for_target(base_paths, req.target_survival)

    inputs = MarketInputs(
        cash=req.cash, setup=req.setup, low=req.low, typical=req.typical, high=req.high,
        price=req.price, unit_cost=req.unit_cost, fixed_cost=req.fixed_cost,
        marketing=req.marketing, orders_per_thousand=req.orders_per_thousand,
        capacity=req.capacity, competition_loss=req.competition_loss,
        price_elasticity=req.price_elasticity,
    )
    scenario_results = [
        run_market_case(inputs, sc, runs=req.runs, cost_multipliers=macro_costs)
        for sc in DEFAULT_SCENARIOS
    ]
    realistic = next(r for r in scenario_results if r.name == "Realistic")
    realistic_case = next(sc for sc in DEFAULT_SCENARIOS if sc.name == "Realistic")

    candidates = [
        ("Raise price +5%", replace(realistic_case, price_adjustment=realistic_case.price_adjustment + 0.05), inputs),
        ("Cut unit cost -10%", realistic_case, replace(inputs, unit_cost=inputs.unit_cost * 0.9)),
        ("Lower price -5%", replace(realistic_case, price_adjustment=realistic_case.price_adjustment - 0.05), inputs),
    ]
    if realistic.average_orders_lost >= 0.5 and inputs.capacity > 0:
        candidates.append((
            "Increase capacity +20%",
            realistic_case,
            replace(inputs, capacity=max(inputs.capacity + 1, round(inputs.capacity * 1.20))),
        ))

    baseline_profit = sum(realistic.profit)
    actions = []
    for label, sc, plan in candidates:
        res = run_market_case(plan, sc, runs=req.runs, cost_multipliers=macro_costs)
        actions.append({
            "action": label,
            "survivalPct": round(100 * res.survival, 1),
            "survivalDelta": round(100 * (res.survival - realistic.survival), 1),
            "profitChange": round(sum(res.profit) - baseline_profit),
        })
    actions.sort(key=lambda a: (a["survivalPct"], a["profitChange"]), reverse=True)

    warnings = [] if macro_costs is not None else [
        "Macro data is unavailable. The inflation chart uses unchanged costs."
    ]
    if realistic.starting_cash < 0:
        warnings.append(f"Setup costs exceed launch capital by ₹{-realistic.starting_cash:,.0f}.")
    if realistic.average_orders_lost >= 0.5:
        warnings.append(f"Capacity bottleneck: misses ~{realistic.average_orders_lost:,.0f} orders/year.")
    be_m1 = realistic.break_even_units[0]
    if be_m1 is None:
        warnings.append("Selling price leaves zero or negative unit margin in Month 1.")
    elif realistic.average_sales[0] < be_m1:
        warnings.append(f"Month 1 avg sales ({realistic.average_sales[0]:,.0f}) below break-even ({be_m1:,} units).")
    if realistic.survival < req.target_survival:
        warnings.append(f"Cash shortage occurs in {100 - realistic.survival * 100:.1f}% of realistic paths.")

    competitor_responses = []
    if req.competitor_scenario:
        move = req.competitor_scenario
        event = CompetitorEvent(move.start, move.duration, move.loss / 100)
        variants = [
            ("Hold price and spend", event),
            ("Cut our price 5%", replace(event, response_price_cut=0.05)),
            ("Increase marketing by INR 5,000", replace(event, extra_marketing=5_000)),
            ("Improve the offer", replace(event, demand_loss_recovery=min(event.extra_demand_loss, 0.05),
                                          differentiation_cost=2_500)),
        ]
        for label, variant in variants:
            outcome = run_market_case(inputs, realistic_case, runs=req.runs, cost_multipliers=macro_costs,
                                      competitor_event=variant)
            competitor_responses.append({
                "action": label,
                "survivalPct": round(outcome.survival * 100, 1),
                "annualProfit": round(sum(outcome.profit)),
                "profitChange": round(sum(outcome.profit) - baseline_profit),
            })

    return {
        "competitorResponses": competitor_responses,
        "kpis": {
            "openingCash": opening_cash,
            "baseSurvivalPct": base_survival_pct,
            "inflationSurvivalPct": inf_survival_pct,
            "inflationDeltaPts": round(inf_survival_pct - base_survival_pct, 1),
            "extraCashForTarget": extra_cash_needed,
            "targetSurvivalPct": round(req.target_survival * 100),
            "firstProfitableMonth": realistic.first_profitable_month,
            "setupPaybackMonth": realistic.setup_payback_month,
            "breakEvenMonth1": be_m1,
        },
        "fanChart": compute_fan_bands(base_paths),
        "inflationFanChart": compute_fan_bands(inf_paths),
        "scenarios": [
            {
                "name": r.name,
                "startingCash": round(r.starting_cash),
                "survivalPct": round(100 * r.survival, 1),
                "meanRunway": round(r.average_months_funded, 1),
                "annualRevenue": round(sum(r.revenue)),
                "annualProfit": round(sum(r.profit)),
                "endingCash": round(r.cash[-1]),
                "firstProfitableMonth": r.first_profitable_month,
                "setupPaybackMonth": r.setup_payback_month,
                "breakEvenM1": r.break_even_units[0],
                "monthlyCash": [round(c) for c in r.cash],
            }
            for r in scenario_results
        ],
        "actions": actions,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# 2. Local Competition Benchmarking & Real-Time Discovery
# ---------------------------------------------------------------------------

class CompetitorOffer(BaseModel):
    competitor: str
    offer: str
    locality: str
    selling_unit: str
    price: float | None
    currency: str = "INR"
    source: str = ""


class CompetitionRequest(BaseModel):
    shop_locality: str
    target_unit: str
    proposed_price: float
    offers: list[CompetitorOffer] = Field(max_length=200)


@app.post("/api/competition/analyze")
def analyze_competition(req: CompetitionRequest):
    offers = [
        {"Competitor": row.competitor, "Offer": row.offer, "Locality": row.locality,
         "Selling unit": row.selling_unit, "Price (INR)": row.price, "Currency": row.currency,
         "Source": row.source}
        for row in req.offers
    ]
    evidence = {"benchmark_market": req.shop_locality, "target_unit": req.target_unit, "competitors": offers}
    analysis = analyze_market_research(evidence, req.proposed_price)
    excluded = [
        {"competitor": row["Competitor"], "offer": row["Offer"], "reason": row["Benchmark status"]}
        for row in analysis["review"] if row["Benchmark status"] != "Included"
    ]
    count = analysis["offer_count"]
    med_price = analysis["price"]
    if med_price is None:
        return {
            "matchedCount": 0, "excludedCount": len(excluded), "medianPrice": None,
            "minPrice": None, "maxPrice": None, "priceDiff": None, "priceDiffPct": None,
            "suggestedCompetitionLoss": 0,
            "verdict": "Add sourced prices for offers with the same market, INR currency and selling unit.",
            "excluded": excluded,
        }
    diff = round(req.proposed_price - med_price, 2)
    diff_pct = round(100 * diff / med_price, 1) if med_price > 0 else None
    price_position = f"{diff_pct:+.1f}% relative to the sourced median" if diff_pct is not None else "Compared with a zero-price median."

    density_pressure = min(0.20, 0.04 * analysis["competitor_count"])
    premium_pressure = max(0.0, min(0.20, (diff_pct / 100) * 0.5)) if diff_pct is not None and diff_pct > 5 else 0.0
    suggested_loss = round(min(0.40, density_pressure + premium_pressure), 3)

    verdict = f"{price_position}. Use demand loss only as a stress-test assumption."

    return {
        "matchedCount": count,
        "excludedCount": len(excluded),
        "medianPrice": med_price,
        "minPrice": analysis["range"][0],
        "maxPrice": analysis["range"][1],
        "priceDiff": diff,
        "priceDiffPct": diff_pct,
        "suggestedCompetitionLoss": suggested_loss,
        "verdict": verdict,
        "excluded": excluded,
    }


class DiscoverRequest(BaseModel):
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    locality: str = Field(min_length=1, max_length=160)
    preset: str = "Cloud Kitchen"


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def _http_json(url: str, data: bytes | None = None, timeout: int = 10):
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": "StartupStressTest/2.0 (hackathon-demo)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


@app.post("/api/competition/discover")
def discover_nearby_competitors(req: DiscoverRequest):
    preset_cfg = {
        "Cloud Kitchen": {
            "osm_filter": '["amenity"~"restaurant|fast_food|food_court"]',
            "keyword": "restaurant",
        },
        "Cafe": {
            "osm_filter": '["amenity"~"cafe|bakery|ice_cream"]',
            "keyword": "cafe",
        },
        "Gym": {
            "osm_filter": '["leisure"~"fitness_centre|sports_centre"]',
            "keyword": "gym",
        },
    }
    cfg = preset_cfg.get(req.preset)
    if cfg is None:
        raise HTTPException(status_code=400, detail="Use online market research for a custom business.")
    lat, lon = req.lat, req.lon

    if lat is None or lon is None:
        try:
            q = urllib.parse.quote(req.locality)
            geo = _http_json(f"https://nominatim.openstreetmap.org/search?format=json&limit=1&q={q}", timeout=6)
            if geo:
                lat, lon = float(geo[0]["lat"]), float(geo[0]["lon"])
        except Exception:
            pass

    discovered = []
    seen = set()

    if lat is not None and lon is not None:
        mirrors = [
            "https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter",
        ]
        for radius in (5000, 10000):
            if len(discovered) >= 5:
                break
            query = (
                f"[out:json][timeout:10];("
                f'node{cfg["osm_filter"]}(around:{radius},{lat},{lon});'
                f'way{cfg["osm_filter"]}(around:{radius},{lat},{lon});'
                f");out center 15;"
            )
            payload = urllib.parse.urlencode({"data": query}).encode("utf-8")
            for mirror in mirrors:
                try:
                    data = _http_json(mirror, data=payload, timeout=10)
                    for el in data.get("elements", []):
                        name = (el.get("tags", {}).get("name") or "").strip()
                        if not name or name.casefold() in seen:
                            continue
                        seen.add(name.casefold())
                        el_lat = el.get("lat") or el.get("center", {}).get("lat")
                        el_lon = el.get("lon") or el.get("center", {}).get("lon")
                        dist = _haversine_km(lat, lon, el_lat, el_lon) if el_lat is not None and el_lon is not None else None
                        discovered.append({
                            "competitor": name,
                            "offer": "Map lead",
                            "locality": req.locality,
                            "selling_unit": "",
                            "price": None,
                            "currency": "INR",
                            "source": f"https://www.openstreetmap.org/{el['type']}/{el['id']}",
                            "distance_km": dist,
                        })
                        if len(discovered) >= 6:
                            break
                    if discovered:
                        break
                except Exception:
                    continue

    if not discovered:
        try:
            q = urllib.parse.quote(f"{cfg['keyword']} in {req.locality}")
            hits = _http_json(f"https://nominatim.openstreetmap.org/search?format=json&limit=6&q={q}", timeout=6)
            for hit in hits:
                name = str(hit.get("display_name", "")).split(",")[0].strip()
                if not name or name.casefold() in seen:
                    continue
                seen.add(name.casefold())
                dist = (
                    _haversine_km(lat, lon, float(hit["lat"]), float(hit["lon"]))
                    if lat is not None and lon is not None
                    else None
                )
                discovered.append({
                    "competitor": name,
                    "offer": "Map lead",
                    "locality": req.locality,
                    "selling_unit": "",
                    "price": None,
                    "currency": "INR",
                    "source": f"https://www.openstreetmap.org/{hit['osm_type']}/{hit['osm_id']}",
                    "distance_km": dist,
                })
        except Exception:
            pass

    return {
        "count": len(discovered),
        "offers": discovered,
    }


# ---------------------------------------------------------------------------
# 3. Voice Advisor Financial Q&A
# ---------------------------------------------------------------------------

class ResearchRequest(BaseModel):
    idea: str = Field(min_length=1, max_length=300)
    customer: str = Field(min_length=1, max_length=180)
    market: str = Field(min_length=1, max_length=140)


@app.post("/api/competition/research")
def discover_market_competitors(req: ResearchRequest):
    provider, _ = live_search_provider()
    try:
        result = research_competitors(req.idea.strip(), req.customer.strip(), req.market.strip())
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {**result, "provider": provider}


class AdvisorRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    preset: str = "Cloud Kitchen"
    kpis: dict = {}
    scenarios: list[dict] = []
    actions: list[dict] = []
    warnings: list[str] = []


@app.post("/api/advisor/ask")
def ask_advisor(req: AdvisorRequest):
    q = req.question.strip().casefold()
    kpis = req.kpis or {}
    actions = req.actions or []
    scenarios = req.scenarios or []

    base_surv = kpis.get("baseSurvivalPct")
    inf_surv = kpis.get("inflationSurvivalPct")
    extra_cash = kpis.get("extraCashForTarget")
    target_pct = kpis.get("targetSurvivalPct", 90)
    opening_cash = kpis.get("openingCash")
    be_m1 = kpis.get("breakEvenMonth1")
    first_prof = kpis.get("firstProfitableMonth")
    payback = kpis.get("setupPaybackMonth")

    if any(w in q for w in ("survival", "survive", "inflation", "risk", "chance")):
        if base_surv is not None:
            answer = (
                f"For {req.preset}, baseline 12-month survival is {base_surv} percent. "
                f"Under inflation stress, survival is {inf_surv} percent."
            )
            if extra_cash and extra_cash > 0:
                answer += f" You would need {extra_cash:,} rupees in extra starting cash to reach the {target_pct} percent survival target."
            return {"answer": answer}

    if any(w in q for w in ("cash", "capital", "funding", "money", "runway", "extra")):
        if extra_cash is not None:
            if extra_cash > 0:
                return {
                    "answer": (
                        f"You open with {opening_cash:,} rupees in working capital. "
                        f"To hit {target_pct} percent simulated survival, the model estimates {extra_cash:,} rupees in additional starting cash."
                    )
                }
            return {
                "answer": (
                    f"You open with {opening_cash:,} rupees in working capital, which already meets the {target_pct} percent survival target with no extra cash required."
                )
            }

    if any(w in q for w in ("break", "payback", "profitable", "profit", "recover")):
        parts = []
        if be_m1 is not None:
            parts.append(f"Month 1 break-even volume is {be_m1:,} units.")
        if first_prof is not None:
            parts.append(f"The first profitable month is Month {first_prof}.")
        if payback is not None:
            parts.append(f"Setup costs are recovered in Month {payback}.")
        if parts:
            return {"answer": " ".join(parts)}

    if any(w in q for w in ("recommend", "action", "should i do", "improve", "next", "lever", "best")):
        if actions:
            top = actions[0]
            return {
                "answer": (
                    f"Your strongest next lever is to {top['action'].lower()}. "
                    f"It moves realistic survival to {top['survivalPct']} percent and changes annual operating profit by {top['profitChange']:+,} rupees."
                )
            }

    if any(w in q for w in ("worst", "best", "scenario", "compare")):
        if scenarios:
            summary = ", ".join(f"{s['name']} at {s['survivalPct']} percent survival" for s in scenarios)
            return {"answer": f"Across scenarios, you have {summary}."}

    if base_surv is not None:
        top_hint = f" Top lever: {actions[0]['action']}." if actions else ""
        return {
            "answer": (
                f"For {req.preset}, baseline survival is {base_surv} percent, inflation survival is {inf_surv} percent, "
                f"and extra cash needed for {target_pct} percent survival is {extra_cash:,} rupees.{top_hint}"
            )
        }

    return {"answer": "Run a simulation first so I can read your live numbers."}



dashboard = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if dashboard.is_dir():
    app.mount("/", StaticFiles(directory=dashboard, html=True), name="dashboard")
