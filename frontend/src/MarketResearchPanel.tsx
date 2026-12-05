import { useState } from 'react';

export interface CompetitorScenario {
  name: string;
  move: string;
  start: number;
  duration: number;
  loss: number;
}

interface ResearchResult {
  provider: string;
  customer_hypothesis: string;
  open_question: string;
  competitors: Array<{
    name: string;
    product: string;
    source: string;
    price: number | null;
    price_source: string;
    price_unit: string;
  }>;
  stress_test: CompetitorScenario & { rationale: string };
}

export default function MarketResearchPanel({ onApply }: { onApply: (move: CompetitorScenario) => void }) {
  const [idea, setIdea] = useState('');
  const [customer, setCustomer] = useState('');
  const [market, setMarket] = useState('India');
  const [result, setResult] = useState<ResearchResult | null>(null);
  const [error, setError] = useState('');
  const [searching, setSearching] = useState(false);

  async function search() {
    setSearching(true);
    setResult(null);
    setError('');
    try {
      const response = await fetch('/api/competition/research', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ idea: idea.trim(), customer: customer.trim(), market: market.trim() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the search inputs.');
      setResult(data);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : 'Competitor search failed.');
    } finally {
      setSearching(false);
    }
  }

  const inputClass = 'rounded-lg border border-slate-700 bg-slate-950 p-2 text-slate-100';
  return (
    <section className="glass-panel space-y-4 rounded-2xl p-6">
      <h2 className="font-bold text-white">Find startup competitors</h2>
      <p className="text-xs text-slate-400">This sends your search terms to Tavily when configured, or to Ollama hosted search. The Ollama model analyzes the results on your laptop.</p>
      <form className="grid gap-3 text-xs md:grid-cols-3" onSubmit={(event) => {event.preventDefault(); void search();}}>
        <label className="grid gap-1">Business idea
          <input className={inputClass} required maxLength={300} disabled={searching}
            value={idea} onChange={(event) => { setIdea(event.target.value); setResult(null); }}
            placeholder="Appointment booking software" />
        </label>
        <label className="grid gap-1">Target customers
          <input className={inputClass} required maxLength={180} disabled={searching}
            value={customer} onChange={(event) => { setCustomer(event.target.value); setResult(null); }}
            placeholder="Independent salon owners" />
        </label>
        <label className="grid gap-1">Market
          <input className={inputClass} required maxLength={140} disabled={searching}
            value={market} onChange={(event) => { setMarket(event.target.value); setResult(null); }} />
        </label>
        <button className="rounded-lg bg-emerald-400 px-4 py-2 font-bold text-slate-950 disabled:opacity-50"
          disabled={searching || !idea.trim() || !customer.trim() || !market.trim()}>
          {searching ? 'Searching…' : 'Find competitors and draft a stress test'}
        </button>
      </form>
      {error && <p role="alert" className="text-sm text-amber-300">{error}</p>}
      {result && (
        <div className="space-y-3 text-sm">
          <p className="text-slate-400">Search provider: {result.provider}</p>
          <p>{result.customer_hypothesis}</p>
          <p className="text-slate-400">{result.open_question}</p>
          <ul className="space-y-2">
            {result.competitors.map((row) => (
              <li key={row.name} className="rounded-lg border border-slate-800 p-3">
                <p><a href={row.source} target="_blank" rel="noreferrer" className="font-bold text-cyan-300">{row.name} ↗</a> · {row.product}</p>
                <p className="text-xs text-slate-400">{row.price === null ? 'Price unavailable in the retrieved evidence' :
                  <a href={row.price_source} target="_blank" rel="noreferrer" className="text-cyan-300">
                    ₹{row.price.toLocaleString('en-IN')} · {row.price_unit} ↗
                  </a>}</p>
              </li>
            ))}
          </ul>
          <p className="font-medium">{result.stress_test.name} · {result.stress_test.move}</p>
          <p className="text-slate-400">{result.stress_test.rationale}</p>
          <p className="text-xs text-slate-400">Hypothetical stress test. Assumes {result.stress_test.loss} percentage points of additional demand loss during months {result.stress_test.start}–{result.stress_test.start + result.stress_test.duration - 1}.</p>
          <button type="button" className="rounded-lg bg-amber-300 px-4 py-2 font-bold text-slate-950"
            onClick={() => onApply(result.stress_test)}>Run competitor stress test</button>
        </div>
      )}
    </section>
  );
}
