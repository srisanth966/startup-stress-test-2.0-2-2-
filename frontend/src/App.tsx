import { useEffect, useRef, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Building2,
  Coffee,
  Dumbbell,
  Flame,
  FlaskConical,
  Play,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  UtensilsCrossed,
  Wallet,
} from 'lucide-react';
import CompetitionPanel from './CompetitionPanel';
import VoiceAssistant from './VoiceAssistant';
import MarketResearchPanel from './MarketResearchPanel';
import type { CompetitorScenario } from './MarketResearchPanel';

interface SimInputs {
  cash: number;
  setup: number;
  low: number;
  typical: number;
  high: number;
  price: number;
  unit_cost: number;
  fixed_cost: number;
  marketing: number;
  orders_per_thousand: number;
  capacity: number;
  competition_loss: number;
  price_elasticity: number;
  competitor_scenario?: CompetitorScenario;
}

const PRESETS: Record<string, SimInputs> = {
  'Cloud Kitchen': {
    cash: 100000,
    setup: 0,
    low: 220,
    typical: 320,
    high: 450,
    price: 220,
    unit_cost: 120,
    fixed_cost: 38000,
    marketing: 0,
    orders_per_thousand: 0,
    capacity: 0,
    competition_loss: 0,
    price_elasticity: 1.0,
  },
  Cafe: {
    cash: 250000,
    setup: 60000,
    low: 500,
    typical: 750,
    high: 1050,
    price: 180,
    unit_cost: 65,
    fixed_cost: 75000,
    marketing: 5000,
    orders_per_thousand: 15,
    capacity: 0,
    competition_loss: 0.05,
    price_elasticity: 1.1,
  },
  'Custom startup': {
    cash: 100000, setup: 0, low: 50, typical: 100, high: 150,
    price: 500, unit_cost: 150, fixed_cost: 30000, marketing: 0,
    orders_per_thousand: 0, capacity: 0, competition_loss: 0, price_elasticity: 1.0,
  },
  Gym: {
    cash: 400000,
    setup: 150000,
    low: 45,
    typical: 70,
    high: 100,
    price: 1500,
    unit_cost: 150,
    fixed_cost: 85000,
    marketing: 8000,
    orders_per_thousand: 3,
    capacity: 150,
    competition_loss: 0.05,
    price_elasticity: 0.8,
  },
};

const PRESET_ICONS: Record<string, any> = {
  'Cloud Kitchen': UtensilsCrossed,
  Cafe: Coffee,
  Gym: Dumbbell,
};

const formatINR = (n: number) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(n);

export default function App() {
  const [presetName, setPresetName] = useState<string>('Cloud Kitchen');
  const [inputs, setInputs] = useState<SimInputs>(PRESETS['Cloud Kitchen']);
  const [activeTab, setActiveTab] = useState<'overview' | 'pilot' | 'capex' | 'scenarios'>('overview');
  const [chartMode, setChartMode] = useState<'baseline' | 'inflation'>('baseline');
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const simulationRequest = useRef(0);

  const [pilotUnits, setPilotUnits] = useState(100);
  const [pilotDays, setPilotDays] = useState(5);
  const [plannedDays, setPlannedDays] = useState(25);

  const runSimulation = async (overrideInputs?: SimInputs) => {
    const request = ++simulationRequest.current;
    setLoading(true);
    setError('');
    setData(null);
    try {
      const res = await fetch('/api/simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(overrideInputs ?? inputs),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(typeof json.detail === "string" ? json.detail : "Check the simulation inputs.");
      if (request === simulationRequest.current) setData(json);
    } catch (err) {
      if (request === simulationRequest.current) setError(err instanceof Error ? err.message : 'Simulation failed.');
    } finally {
      if (request === simulationRequest.current) setLoading(false);
    }
  };

  useEffect(() => {
    runSimulation(PRESETS['Cloud Kitchen']);
  }, []);

  const handlePresetChange = (name: string) => {
    setPresetName(name);
    const nextInputs = PRESETS[name];
    if (!nextInputs) return;
    setInputs(nextInputs);
    runSimulation(nextInputs);
  };

  const pilotMonthlyRate = pilotDays > 0 ? Math.round((pilotUnits / pilotDays) * plannedDays) : 0;

  const applyPilotRate = () => {
    const updated: SimInputs = {
      ...inputs,
      typical: pilotMonthlyRate,
      low: Math.round(pilotMonthlyRate * 0.75),
      high: Math.round(pilotMonthlyRate * 1.25),
    };
    setInputs(updated);
    runSimulation(updated);
    setActiveTab('overview');
  };

  const survivalBadge = (pct: number) =>
    pct >= 80
      ? 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30'
      : pct >= 50
      ? 'text-amber-300 bg-amber-500/15 border-amber-500/30'
      : 'text-rose-300 bg-rose-500/15 border-rose-500/30';

  const survivalBarColor = (pct: number) =>
    pct >= 80
      ? 'from-emerald-500 to-teal-400'
      : pct >= 50
      ? 'from-amber-500 to-yellow-400'
      : 'from-rose-600 to-orange-400';

  const baseSurvival = data?.kpis?.baseSurvivalPct ?? 0;
  const readiness =
    baseSurvival >= 80
      ? {
          label: 'Lower Simulated Cash Risk',
          desc: 'Strong 12-month cash resilience across simulated demand volatility.',
          dot: 'bg-emerald-400',
          border: 'border-emerald-500/25 bg-emerald-500/[0.06]',
          text: 'text-emerald-300',
        }
      : baseSurvival >= 50
      ? {
          label: 'Moderate Cash Risk',
          desc: 'Survives typical months, but vulnerable to demand dips or inflation shocks.',
          dot: 'bg-amber-400',
          border: 'border-amber-500/25 bg-amber-500/[0.06]',
          text: 'text-amber-300',
        }
      : {
          label: 'High Insolvency Risk',
          desc: 'Validate demand with a paid pilot, cut unit costs, or secure extra runway before launching.',
          dot: 'bg-rose-500',
          border: 'border-rose-500/25 bg-rose-500/[0.06]',
          text: 'text-rose-300',
        };

  const activeFanData =
    chartMode === 'inflation' ? data?.inflationFanChart : data?.fanChart;

  return (
    <div className="min-h-screen text-slate-100 flex">
      <aside className="w-80 shrink-0 border-r border-slate-800/80 bg-[#070B18]/95 backdrop-blur-xl p-5 flex flex-col gap-5 overflow-y-auto">
        <div className="flex items-center gap-3 pb-3 border-b border-slate-800/80">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-emerald-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-emerald-950/60">
            <Activity className="w-5 h-5 text-slate-950 stroke-[2.5]" />
          </div>
          <div>
            <div className="font-extrabold tracking-tight text-base text-white leading-none">
              StartupStressTest
            </div>
            <p className="text-[11px] text-slate-400 mt-1 font-medium">
              PS-FIN-02 • Monte Carlo Terminal
            </p>
          </div>
        </div>

        <div className="space-y-2">
          <p className="text-[10px] uppercase tracking-widest text-slate-500 font-bold">
            Business Model Preset
          </p>
          <div className="grid grid-cols-3 gap-1.5">
            {Object.keys(PRESETS).map((name) => {
              const Icon = PRESET_ICONS[name] || Building2;
              const active = presetName === name;
              return (
                <button
                  key={name}
                  onClick={() => handlePresetChange(name)}
                  className={`flex flex-col items-center justify-center gap-1 py-2.5 px-1.5 rounded-xl border text-[11px] font-semibold transition cursor-pointer ${
                    active
                      ? 'bg-emerald-500/15 border-emerald-500/50 text-emerald-300 shadow-inner shadow-emerald-500/10'
                      : 'bg-slate-900/70 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span className="truncate w-full text-center">
                    {name === 'Cloud Kitchen' ? 'Kitchen' : name}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <button
          onClick={() => runSimulation()}
          disabled={loading}
          className="w-full py-3 px-4 rounded-xl bg-gradient-to-r from-emerald-500 via-teal-500 to-cyan-500 hover:brightness-110 active:scale-[0.99] text-slate-950 font-bold text-xs tracking-wide flex items-center justify-center gap-2 shadow-lg shadow-emerald-950/60 transition cursor-pointer"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          {loading ? 'SIMULATING 1,000 PATHS...' : 'RUN 1,000 SIMULATIONS'}
        </button>

        {error && <p role="alert" className="text-xs text-amber-300">{error}</p>}

        <div className="space-y-4 text-xs">
          <div className="p-3.5 rounded-xl bg-slate-900/50 border border-slate-800/80 space-y-2.5">
            <p className="text-[10px] uppercase tracking-widest text-slate-400 font-bold flex items-center gap-1.5">
              <Wallet className="w-3 h-3 text-emerald-400" /> Capital & Setup
            </p>
            <InputRow label="Launch Capital (₹)" value={inputs.cash} onChange={(v) => setInputs({ ...inputs, cash: v })} />
            <InputRow label="Equipment & Fit-out (₹)" value={inputs.setup} onChange={(v) => setInputs({ ...inputs, setup: v })} />
          </div>

          <div className="p-3.5 rounded-xl bg-slate-900/50 border border-slate-800/80 space-y-2.5">
            <p className="text-[10px] uppercase tracking-widest text-slate-400 font-bold">
              Monthly Demand (Units)
            </p>
            <div className="grid grid-cols-3 gap-2">
              <InputRow label="Low" value={inputs.low} onChange={(v) => setInputs({ ...inputs, low: v })} />
              <InputRow label="Typical" value={inputs.typical} onChange={(v) => setInputs({ ...inputs, typical: v })} />
              <InputRow label="High" value={inputs.high} onChange={(v) => setInputs({ ...inputs, high: v })} />
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-slate-900/50 border border-slate-800/80 space-y-2.5">
            <p className="text-[10px] uppercase tracking-widest text-slate-400 font-bold">
              Unit Economics & Risk
            </p>
            <div className="grid grid-cols-2 gap-2">
              <InputRow label="Price (₹)" value={inputs.price} onChange={(v) => setInputs({ ...inputs, price: v })} />
              <InputRow label="Unit Cost (₹)" value={inputs.unit_cost} onChange={(v) => setInputs({ ...inputs, unit_cost: v })} />
            </div>
            <InputRow label="Monthly Fixed Costs (₹)" value={inputs.fixed_cost} onChange={(v) => setInputs({ ...inputs, fixed_cost: v })} />
            <div className="grid grid-cols-2 gap-2">
              <InputRow label="Capacity (0=∞)" value={inputs.capacity} onChange={(v) => setInputs({ ...inputs, capacity: v })} />
              <InputRow
                label="Comp. Loss (%)"
                value={Math.round(inputs.competition_loss * 100)}
                onChange={(v) => setInputs({ ...inputs, competition_loss: Math.min(1, Math.max(0, v / 100)) })}
              />
            </div>
          </div>
        </div>
      </aside>

      <main className="flex-1 p-7 overflow-y-auto max-w-7xl mx-auto w-full space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap gap-1.5 glass-panel p-1.5 rounded-2xl">
            {[
              { id: 'overview', label: '1. Overview & Stress Test', icon: TrendingUp },
              { id: 'pilot', label: '2. Pilot & Competition', icon: FlaskConical },
              { id: 'capex', label: '3. CapEx & Payback', icon: Building2 },
              { id: 'scenarios', label: '4. Scenarios & Levers', icon: ShieldAlert },
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setActiveTab(id as 'overview' | 'pilot' | 'capex' | 'scenarios')}
                className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 transition cursor-pointer ${
                  activeTab === id
                    ? 'bg-gradient-to-r from-emerald-500/20 to-cyan-500/15 text-emerald-300 border border-emerald-500/35 shadow-sm'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/40'
                }`}
              >
                <Icon className="w-3.5 h-3.5" /> {label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 text-xs font-mono text-slate-300 glass-panel px-3.5 py-2 rounded-xl">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>{presetName}</span>
            <span className="text-slate-600">|</span>
            <span className="text-emerald-400">1,000 Paths</span>
          </div>
        </div>

        {data && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <KpiCard
              label="Baseline Survival (12 Mo)"
              value={`${data.kpis.baseSurvivalPct}%`}
              sub="Funded across all 12 months"
              badgeClass={survivalBadge(data.kpis.baseSurvivalPct)}
              progressPct={data.kpis.baseSurvivalPct}
              barGradient={survivalBarColor(data.kpis.baseSurvivalPct)}
            />
            <KpiCard
              label="Inflation-Stressed"
              value={`${data.kpis.inflationSurvivalPct}%`}
              sub={`${data.kpis.inflationDeltaPts} pts vs baseline`}
              badgeClass={survivalBadge(data.kpis.inflationSurvivalPct)}
              progressPct={data.kpis.inflationSurvivalPct}
              barGradient={survivalBarColor(data.kpis.inflationSurvivalPct)}
            />
            <KpiCard
              label={`Extra Cash for ${data.kpis.targetSurvivalPct}% Target`}
              value={formatINR(data.kpis.extraCashForTarget)}
              sub="Reverse capital buffer sizing"
              badgeClass="text-sky-300 bg-sky-500/15 border-sky-500/30"
            />
            <KpiCard
              label="Opening Working Capital"
              value={formatINR(data.kpis.openingCash)}
              sub={inputs.setup > 0 ? `After ${formatINR(inputs.setup)} CapEx` : 'No upfront CapEx deducted'}
              badgeClass="text-slate-300 bg-slate-800/80 border-slate-700"
            />
          </div>
        )}

        {activeTab === 'overview' && data && (
          <div className="space-y-5">
            <div className={`rounded-2xl border px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 ${readiness.border}`}>
              <div className="flex items-center gap-3">
                <span className={`w-2.5 h-2.5 rounded-full ${readiness.dot} animate-pulse`} />
                <div>
                  <span className={`text-xs font-bold uppercase tracking-wider ${readiness.text}`}>
                    {readiness.label}
                  </span>
                  <p className="text-xs text-slate-300 mt-0.5">{readiness.desc}</p>
                </div>
              </div>
              <span className="text-xs font-mono text-slate-400">
                Unit Margin: <strong className="text-slate-100">{formatINR(inputs.price - inputs.unit_cost)}</strong> / unit
              </span>
            </div>

            <div className="glass-panel rounded-2xl p-6">
              <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
                <div>
                  <h2 className="text-base font-bold text-white flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-emerald-400" />
                    Monte Carlo Cash-Flow Fan Chart (P10 / Median / P90)
                  </h2>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Shaded envelope shows 80% of simulated cash trajectories against the ₹0 insolvency threshold.
                  </p>
                </div>

                <div className="flex bg-slate-950/90 p-1 rounded-xl border border-slate-800 text-xs">
                  <button
                    onClick={() => setChartMode('baseline')}
                    className={`px-3 py-1.5 rounded-lg font-semibold transition cursor-pointer ${
                      chartMode === 'baseline'
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    Baseline
                  </button>
                  <button
                    onClick={() => setChartMode('inflation')}
                    className={`px-3 py-1.5 rounded-lg font-semibold flex items-center gap-1.5 transition cursor-pointer ${
                      chartMode === 'inflation'
                        ? 'bg-rose-500/20 text-rose-300 border border-rose-500/30'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <Flame className="w-3.5 h-3.5" /> Inflation Shock
                  </button>
                </div>
              </div>

              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={activeFanData}>
                    <defs>
                      <linearGradient id="p90Grad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={chartMode === 'inflation' ? '#F43F5E' : '#10B981'} stopOpacity={0.32} />
                        <stop offset="95%" stopColor={chartMode === 'inflation' ? '#F43F5E' : '#10B981'} stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                    <XAxis dataKey="month" stroke="#64748B" tickFormatter={(m) => `M${m}`} tick={{ fontSize: 11 }} />
                    <YAxis stroke="#64748B" tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'rgba(15, 23, 42, 0.96)',
                        borderColor: '#334155',
                        borderRadius: '12px',
                        fontSize: '12px',
                      }}
                      formatter={(val: any) => formatINR(Number(val))}
                    />
                    <ReferenceLine y={0} stroke="#F43F5E" strokeDasharray="4 4" strokeWidth={2} />
                    <Area
                      type="monotone"
                      dataKey="p90"
                      name="90th Percentile"
                      stroke={chartMode === 'inflation' ? '#FB7185' : '#34D399'}
                      strokeWidth={2}
                      fill="url(#p90Grad)"
                    />
                    <Area
                      type="monotone"
                      dataKey="p50"
                      name="Median Path"
                      stroke="#38BDF8"
                      strokeWidth={2.5}
                      fill="none"
                    />
                    <Area
                      type="monotone"
                      dataKey="p10"
                      name="10th Percentile"
                      stroke="#F43F5E"
                      strokeWidth={1.75}
                      fill="none"
                      strokeDasharray="4 4"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            {data.warnings.length > 0 && (
              <div className="bg-rose-950/25 border border-rose-500/30 rounded-2xl p-4 space-y-2 backdrop-blur-md">
                <div className="flex items-center gap-2 text-rose-400 font-bold text-xs uppercase tracking-wider">
                  <AlertTriangle className="w-4 h-4" /> Risk Signals Detected
                </div>
                <ul className="list-disc list-inside text-xs text-rose-200/90 space-y-1">
                  {data.warnings.map((w: string, i: number) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {activeTab === 'pilot' && (
          <div className="space-y-6">
            <div className="glass-panel rounded-2xl p-6 max-w-2xl space-y-5">
              <div>
                <h2 className="text-base font-bold text-white">Pilot Sales Run-Rate Extrapolator</h2>
                <p className="text-xs text-slate-400 mt-1">
                  Anchor demand assumptions in observed pilot sales before committing capital.
                </p>
              </div>
              <div className="grid grid-cols-3 gap-4 text-xs">
                <InputRow label="Units Sold in Pilot" value={pilotUnits} onChange={setPilotUnits} />
                <InputRow label="Pilot Days Observed" value={pilotDays} onChange={setPilotDays} />
                <InputRow label="Planned Days / Month" value={plannedDays} onChange={setPlannedDays} />
              </div>
              <div className="p-4 rounded-xl bg-slate-950/90 border border-slate-800 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <p className="text-xs text-slate-400">Extrapolated Monthly Demand</p>
                  <p className="text-2xl font-mono font-bold text-emerald-400 mt-0.5">
                    {pilotMonthlyRate.toLocaleString()} units / mo
                  </p>
                </div>
                <button
                  onClick={applyPilotRate}
                  className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-500 hover:brightness-110 text-slate-950 text-xs font-bold flex items-center gap-2 cursor-pointer"
                >
                  Use as Typical Demand <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>

            <MarketResearchPanel onApply={(move) => {
              const updated = { ...inputs, competitor_scenario: move };
              setInputs(updated);
              runSimulation(updated);
              setActiveTab('scenarios');
            }} />
            <CompetitionPanel
              key={presetName}
              proposedPrice={inputs.price}
              presetName={presetName}
              onApplyCompetitionLoss={(loss) => {
                const updated = { ...inputs, competition_loss: loss };
                setInputs(updated);
                runSimulation(updated);
                setActiveTab('scenarios');
              }}
            />
          </div>
        )}

        {activeTab === 'capex' && data && (
          <div className="glass-panel rounded-2xl p-6 space-y-5">
            <div>
              <h2 className="text-base font-bold text-white">Setup Cost & Payback Milestones</h2>
              <p className="text-xs text-slate-400 mt-1">
                Distinguishes monthly operating break-even from full upfront CapEx recovery.
              </p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800">
                <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Month 1 Break-Even Volume</p>
                <p className="text-3xl font-mono font-bold text-white mt-2">
                  {data.kpis.breakEvenMonth1 ?? 'N/A'} <span className="text-sm text-slate-400 font-sans">units</span>
                </p>
              </div>
              <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800">
                <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">First Profitable Month</p>
                <p className="text-3xl font-mono font-bold text-sky-400 mt-2">
                  {data.kpis.firstProfitableMonth ? `Month ${data.kpis.firstProfitableMonth}` : 'Outside 12m'}
                </p>
              </div>
              <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800">
                <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Setup Cost Payback Month</p>
                <p className="text-3xl font-mono font-bold text-emerald-400 mt-2">
                  {data.kpis.setupPaybackMonth !== null ? `Month ${data.kpis.setupPaybackMonth}` : 'Not recovered'}
                </p>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'scenarios' && data?.competitorResponses?.length > 0 && (
          <section className="glass-panel mb-6 overflow-x-auto rounded-2xl p-6">
            <h2 className="font-bold text-white">Competitor response comparison</h2>
            <p className="mt-1 text-sm text-slate-400">{inputs.competitor_scenario?.name} · {inputs.competitor_scenario?.move}</p>
            <table className="mt-3 w-full text-left text-sm">
              <thead><tr><th>Response</th><th>12-month survival</th><th>Annual profit</th><th>Profit change vs no move</th></tr></thead>
              <tbody>{data.competitorResponses.map((row: {action: string; survivalPct: number; annualProfit: number; profitChange: number}) => (
                <tr key={row.action} className="border-t border-slate-800">
                  <td className="py-2">{row.action}</td><td>{row.survivalPct}%</td>
                  <td>{formatINR(row.annualProfit)}</td><td>{formatINR(row.profitChange)}</td>
                </tr>
              ))}</tbody>
            </table>
          </section>
        )}
        {activeTab === 'scenarios' && data && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {data.scenarios.map((sc: any) => (
                <div key={sc.name} className="glass-panel rounded-2xl p-5 flex flex-col justify-between gap-4">
                  <div>
                    <div className="flex justify-between items-center mb-3">
                      <h3 className="font-bold text-sm text-white">{sc.name}</h3>
                      <span className={`text-xs font-mono px-2.5 py-0.5 rounded-lg border ${survivalBadge(sc.survivalPct)}`}>
                        {sc.survivalPct}% Survival
                      </span>
                    </div>
                    <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden mb-4">
                      <div
                        className={`h-full rounded-full bg-gradient-to-r ${survivalBarColor(sc.survivalPct)}`}
                        style={{ width: `${Math.min(100, Math.max(2, sc.survivalPct))}%` }}
                      />
                    </div>
                    <div className="space-y-2 text-xs text-slate-300 font-mono">
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">12m Operating Profit</span>
                        <span>{formatINR(sc.annualProfit)}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">Mean Ending Cash</span>
                        <span>{formatINR(sc.endingCash)}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500 font-sans">Mean Runway</span>
                        <span>{sc.meanRunway} mo</span>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div className="glass-panel rounded-2xl p-6">
              <h2 className="text-base font-bold text-white mb-1">
                Strategic Action Sensitivity (Survival Impact)
              </h2>
              <p className="text-xs text-slate-400 mb-4">
                Ranked by simulated 12-month survival gain over the Realistic baseline.
              </p>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.actions} layout="vertical" margin={{ left: 30 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" horizontal={false} />
                    <XAxis type="number" stroke="#64748B" unit="%" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="action" stroke="#E2E8F0" width={145} tick={{ fontSize: 12 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'rgba(15, 23, 42, 0.96)',
                        borderColor: '#334155',
                        borderRadius: '10px',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="survivalPct" name="Resulting Survival %" radius={[0, 8, 8, 0]}>
                      {data.actions.map((entry: any, index: number) => (
                        <Cell key={index} fill={entry.survivalDelta >= 0 ? '#10B981' : '#F43F5E'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}
      </main>

      <VoiceAssistant
        presetName={presetName}
        data={data}
        onSwitchPreset={handlePresetChange}
        onSwitchTab={setActiveTab}
        onRunSimulation={() => runSimulation()}
      />
    </div>
  );
}

function InputRow({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
}) {
  return (
    <label className="block">
      <span className="text-slate-400 block mb-1 text-[11px]">{label}</span>
      <input
        type="number"
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full bg-slate-950/90 border border-slate-800 rounded-lg px-2.5 py-1.5 text-slate-100 font-mono text-xs focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500/30 transition"
      />
    </label>
  );
}

function KpiCard({
  label,
  value,
  sub,
  badgeClass,
  progressPct,
  barGradient,
}: {
  label: string;
  value: string;
  sub: string;
  badgeClass: string;
  progressPct?: number;
  barGradient?: string;
}) {
  return (
    <div className="glass-panel rounded-2xl p-4.5 hover:border-emerald-500/35 transition duration-200">
      <p className="text-[10px] uppercase tracking-widest text-slate-400 font-bold">{label}</p>
      <p className="text-2xl font-mono font-bold mt-1.5 text-white tracking-tight">{value}</p>
      {progressPct !== undefined && barGradient && (
        <div className="w-full h-1.5 bg-slate-800/90 rounded-full overflow-hidden mt-2.5">
          <div
            className={`h-full rounded-full bg-gradient-to-r ${barGradient} transition-all duration-500`}
            style={{ width: `${Math.min(100, Math.max(2, progressPct))}%` }}
          />
        </div>
      )}
      <span className={`inline-block mt-2.5 text-[11px] px-2 py-0.5 rounded-md border ${badgeClass}`}>
        {sub}
      </span>
    </div>
  );
}
