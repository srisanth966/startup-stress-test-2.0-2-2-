import { useState } from 'react';
import {
  MapPin,
  Plus,
  Search,
  Trash2,
  ArrowRight,
  FilterX,
  Crosshair,
  Globe,
  Navigation,
  Radar,
} from 'lucide-react';

export interface CompetitorOffer {
  competitor: string;
  offer: string;
  locality: string;
  selling_unit: string;
  price: number | null;
  currency: string;
  source: string;
  distance_km?: number | null;
}

interface Coords {
  lat: number;
  lon: number;
  label: string;
}

interface Props {
  proposedPrice: number;
  presetName: string;
  onApplyCompetitionLoss: (lossFraction: number) => void;
}

interface PresetMeta {
  unit: string;
  basePrice: number;
}

const PRESET_CONFIG: Record<string, PresetMeta> = {
  'Cloud Kitchen': {
    unit: 'single order',
    basePrice: 220,
  },
  Cafe: {
    unit: 'single beverage',
    basePrice: 175,
  },
  Gym: {
    unit: 'membership',
    basePrice: 1450,
  },
};

function distanceKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const R = 6371;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const sinLat = Math.sin(dLat / 2);
  const sinLon = Math.sin(dLon / 2);
  const h =
    sinLat * sinLat +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * sinLon * sinLon;
  return Math.round(2 * R * Math.asin(Math.sqrt(h)) * 10) / 10;
}

export default function CompetitionPanel({
  proposedPrice,
  presetName,
  onApplyCompetitionLoss,
}: Props) {
  const meta = PRESET_CONFIG[presetName] || { unit: 'unit', basePrice: 0 };
  const mappedPreset = presetName in PRESET_CONFIG;

  const [locationMode, setLocationMode] = useState<'live' | 'other'>('other');
  const [locality, setLocality] = useState('Adyar, Chennai');
  const [liveCoords, setLiveCoords] = useState<Coords | null>(null);
  const [otherQuery, setOtherQuery] = useState('');
  const [otherCoords, setOtherCoords] = useState<Coords | null>(null);
  const [locStatus, setLocStatus] = useState<string>('');
  const [locLoading, setLocLoading] = useState(false);

  const [targetUnit, setTargetUnit] = useState(meta.unit);
  const [offers, setOffers] = useState<CompetitorOffer[]>([]);
  const [analysis, setAnalysis] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [scanning, setScanning] = useState(false);

  const [newOffer, setNewOffer] = useState<CompetitorOffer>({
    competitor: '',
    offer: '',
    locality: 'Adyar, Chennai',
    selling_unit: meta.unit,
    price: null,
    currency: 'INR',
    source: '',
  });

  const activeCoords = locationMode === 'live' ? liveCoords : otherCoords;

  const scanNearbyCompetitors = async (
    coords: Coords | null,
    activeLoc: string,
    currentPreset: string
  ) => {
    const presetMeta = PRESET_CONFIG[currentPreset];
    if (!presetMeta) return;
    setTargetUnit(presetMeta.unit);
    setNewOffer((prev) => ({
      ...prev,
      locality: activeLoc,
      selling_unit: presetMeta.unit,
      price: null,
    }));

    setOffers((previous) => previous.filter((row) => row.price !== null));
    setAnalysis(null);
    setScanning(true);
    setLocStatus(`Fetching real-time ${currentPreset} places around ${activeLoc}...`);

    try {
      const res = await fetch('/api/competition/discover', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          lat: coords?.lat ?? null,
          lon: coords?.lon ?? null,
          locality: activeLoc,
          preset: currentPreset,
        }),
      });
      const json = await res.json();

      if (!res.ok) throw new Error('Discovery service rejected the search.');
      if (json.offers && json.offers.length > 0) {
        setOffers((previous) => [...previous.filter((row) => row.price !== null), ...json.offers]);
        setLocStatus(
          `Found ${json.offers.length} real-time ${currentPreset} competitor(s) around ${activeLoc}.`
        );
      } else {
        setLocStatus(
          `No real-time ${currentPreset} competitors found within 10 km of ${activeLoc}. Add any local competitors manually below.`
        );
      }
    } catch {
      setLocStatus(
        `Could not reach discovery service for ${activeLoc}. Add competitors manually below.`
      );
    } finally {
      setScanning(false);
    }
  };

  const detectLiveLocation = () => {
    if (!navigator.geolocation) {
      setLocStatus('Geolocation is not supported by this browser.');
      return;
    }
    setLocLoading(true);
    setLocStatus('Fetching live GPS coordinates...');

    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = pos.coords.latitude;
        const lon = pos.coords.longitude;
        let label = `${lat.toFixed(4)}, ${lon.toFixed(4)}`;

        try {
          const res = await fetch(
            `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}`
          );
          const json = await res.json();
          const addr = json.address || {};
          const area = addr.suburb || addr.neighbourhood || addr.town || addr.village || '';
          const city = addr.city || addr.state_district || addr.state || '';
          const resolved = [area, city].filter(Boolean).join(', ');
          if (resolved) label = resolved;
        } catch {
          // Offline fallback
        }

        const coords: Coords = { lat, lon, label };
        setLiveCoords(coords);
        setLocationMode('live');
        setLocality(label);
        setLocLoading(false);
        scanNearbyCompetitors(coords, label, presetName);
      },
      (err) => {
        setLocStatus(`Location access denied (${err.message}). Type a locality manually.`);
        setLocLoading(false);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const searchOtherPlace = async () => {
    const q = otherQuery.trim();
    if (!q) return;
    setLocLoading(true);
    setLocStatus(`Looking up "${q}"...`);

    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(q)}`
      );
      const results = await res.json();
      if (results && results.length > 0) {
        const hit = results[0];
        const parts = String(hit.display_name).split(',').map((s: string) => s.trim());
        const shortLabel = parts.slice(0, 2).join(', ');
        const coords: Coords = {
          lat: parseFloat(hit.lat),
          lon: parseFloat(hit.lon),
          label: shortLabel,
        };
        setOtherCoords(coords);
        setLocationMode('other');
        setLocality(shortLabel);
        setLocLoading(false);
        scanNearbyCompetitors(coords, shortLabel, presetName);
        return;
      }
    } catch {
      // Offline fallback
    }

    setLocationMode('other');
    setLocality(q);
    setLocLoading(false);
    scanNearbyCompetitors(null, q, presetName);
  };

  const addOffer = () => {
    if (!newOffer.competitor.trim() || !newOffer.offer.trim() || !newOffer.source.trim() || newOffer.price === null) return;
    setAnalysis(null);
    setOffers([...offers, newOffer]);
    setNewOffer({ ...newOffer, competitor: '', offer: '', price: null, source: '' });
  };

  const removeOffer = (idx: number) => {
    setOffers(offers.filter((_, i) => i !== idx));
    setAnalysis(null);
  };

  const runAnalysis = async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/competition/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          shop_locality: locality,
          target_unit: targetUnit,
          proposed_price: proposedPrice,
          offers,
        }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error("Competition analysis failed.");
      setAnalysis(json);
    } catch (err) {
      setAnalysis(null);
      setLocStatus('Could not analyze the current offers. Check that the API is running.');
    } finally {
      setLoading(false);
    }
  };

  const gapKm =
    liveCoords && otherCoords
      ? distanceKm(liveCoords.lat, liveCoords.lon, otherCoords.lat, otherCoords.lon)
      : null;

  return (
    <div className="glass-panel rounded-2xl p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <MapPin className="w-4 h-4 text-emerald-400" /> {presetName} Location & Local Competition
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Compare your ₹{proposedPrice} price with sourced offers. Nearby map listings are leads with no published price.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => scanNearbyCompetitors(activeCoords, locality, presetName)}
            disabled={scanning || !mappedPreset}
            className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <Radar className="w-3.5 h-3.5 text-sky-400" />
            {scanning ? 'Scanning...' : 'Rescan Area'}
          </button>
          <button
            onClick={runAnalysis}
            disabled={loading}
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-500 hover:brightness-110 text-slate-950 text-xs font-bold flex items-center gap-2 cursor-pointer"
          >
            <Search className="w-3.5 h-3.5" />
            {loading ? 'Analyzing...' : 'Analyze Local Competition'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 bg-slate-950/70 border border-slate-800 rounded-xl p-4 text-xs">
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-slate-300 font-semibold flex items-center gap-1.5">
              <Crosshair className="w-3.5 h-3.5 text-emerald-400" /> Live Location (GPS)
            </span>
            {locationMode === 'live' && (
              <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                Active
              </span>
            )}
          </div>
          <button
            onClick={detectLiveLocation}
            disabled={locLoading || !mappedPreset}
            className="w-full py-2 px-3 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 font-medium flex items-center justify-center gap-2 cursor-pointer"
          >
            <Crosshair className="w-3.5 h-3.5 text-emerald-400" />
            {locLoading ? 'Detecting...' : 'Use My Live Location'}
          </button>
          {liveCoords && (
            <p className="text-[11px] text-slate-400 font-mono">
              {liveCoords.label} ({liveCoords.lat.toFixed(3)}, {liveCoords.lon.toFixed(3)})
            </p>
          )}
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-slate-300 font-semibold flex items-center gap-1.5">
              <Globe className="w-3.5 h-3.5 text-sky-400" /> Another Place (Target Shop Area)
            </span>
            {locationMode === 'other' && (
              <span className="text-[10px] px-2 py-0.5 rounded bg-sky-500/15 text-sky-400 border border-sky-500/30">
                Active
              </span>
            )}
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={otherQuery}
              onChange={(e) => setOtherQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && searchOtherPlace()}
              placeholder="e.g., T. Nagar, Chennai or Madurai"
              className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-sky-500"
            />
            <button
              onClick={searchOtherPlace}
              disabled={locLoading || !mappedPreset}
              className="px-3 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold cursor-pointer"
            >
              Set Place
            </button>
          </div>
          {otherCoords && (
            <p className="text-[11px] text-slate-400 font-mono">
              {otherCoords.label} ({otherCoords.lat.toFixed(3)}, {otherCoords.lon.toFixed(3)})
            </p>
          )}
        </div>
      </div>

      {(locStatus || gapKm !== null) && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2">
          <span className="text-slate-300">{locStatus}</span>
          {gapKm !== null && (
            <span className="font-mono text-sky-400 flex items-center gap-1.5">
              <Navigation className="w-3.5 h-3.5" />
              Distance from Live Location: {gapKm} km
            </span>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        <label className="block">
          <span className="text-slate-400 block mb-1">Active Shop Locality (Used for Filtering)</span>
          <input
            type="text"
            value={locality}
            onChange={(e) => setLocality(e.target.value)}
            className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-emerald-500"
          />
        </label>
        <label className="block">
          <span className="text-slate-400 block mb-1">Comparable Selling Unit</span>
          <input
            type="text"
            value={targetUnit}
            onChange={(e) => setTargetUnit(e.target.value)}
            className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-emerald-500"
          />
        </label>
      </div>

      <div className="overflow-x-auto border border-slate-800 rounded-xl">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-950 text-slate-400 uppercase text-[10px]">
            <tr>
              <th className="px-3 py-2.5">Competitor</th>
              <th className="px-3 py-2.5">Offer</th>
              <th className="px-3 py-2.5">Locality</th>
              <th className="px-3 py-2.5">Unit</th>
              <th className="px-3 py-2.5">Price (₹)</th>
              <th className="px-3 py-2.5">Source / Distance</th>
              <th className="px-3 py-2.5"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {offers.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-400">
                  {scanning
                    ? `Scanning nearby ${presetName} competitors around ${locality}...`
                    : `No ${presetName} competitors found around ${locality}. Use the form below to add one manually.`}
                </td>
              </tr>
            ) : (
              offers.map((o, idx) => (
                <tr key={idx} className="hover:bg-slate-800/30">
                  <td className="px-3 py-2 font-medium text-slate-200">{o.competitor}</td>
                  <td className="px-3 py-2 text-slate-300">{o.offer}</td>
                  <td className="px-3 py-2 text-slate-400">{o.locality}</td>
                  <td className="px-3 py-2 font-mono text-slate-300">{o.selling_unit}</td>
                  <td className="px-3 py-2 font-mono text-emerald-400">{o.price === null ? 'Unavailable' : `₹${o.price}`}</td>
                  <td className="px-3 py-2 text-slate-400">
                    {/^https?:\/\//i.test(o.source) ? <a href={o.source} target="_blank" rel="noreferrer" className="text-cyan-300">Source ↗</a> : o.source}
                    {o.distance_km != null && ` · ${o.distance_km} km`}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <button
                      onClick={() => removeOffer(idx)}
                      className="text-slate-500 hover:text-rose-400 cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-7 gap-2 text-xs">
        <input
          placeholder="Competitor"
          value={newOffer.competitor}
          onChange={(e) => setNewOffer({ ...newOffer, competitor: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5"
        />
        <input
          placeholder="Offer"
          value={newOffer.offer}
          onChange={(e) => setNewOffer({ ...newOffer, offer: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5"
        />
        <input
          placeholder="Locality"
          value={newOffer.locality}
          onChange={(e) => setNewOffer({ ...newOffer, locality: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5"
        />
        <input
          placeholder="Selling unit"
          value={newOffer.selling_unit}
          onChange={(e) => setNewOffer({ ...newOffer, selling_unit: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5"
        />
        <input
          type="number"
          placeholder="Price"
          min="0"
          value={newOffer.price ?? ''}
          onChange={(e) => setNewOffer({ ...newOffer, price: e.target.value === '' ? null : Number(e.target.value) })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5 font-mono"
        />
        <input
          placeholder="Source URL or quote reference"
          value={newOffer.source}
          onChange={(e) => setNewOffer({ ...newOffer, source: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5"
        />
        <button
          onClick={addOffer}
          className="bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg px-3 py-1.5 font-semibold flex items-center justify-center gap-1 cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" /> Add
        </button>
      </div>

      {analysis && (
        <div className="space-y-4 pt-2 border-t border-slate-800">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <p className="text-xs text-slate-400">Local Median Price</p>
              <p className="text-xl font-mono font-bold text-slate-100 mt-1">
                {analysis.medianPrice !== null ? `₹${analysis.medianPrice}` : 'N/A'}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                {analysis.matchedCount} matched • {analysis.excludedCount} excluded
              </p>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <p className="text-xs text-slate-400">Your Price Position</p>
              <p className="text-xl font-mono font-bold text-sky-400 mt-1">
                {analysis.priceDiffPct !== null
                  ? `${analysis.priceDiffPct > 0 ? '+' : ''}${analysis.priceDiffPct}%`
                  : 'N/A'}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">vs local comparable median</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 flex flex-col justify-between">
              <div>
                <p className="text-xs text-slate-400">Illustrative demand-loss assumption</p>
                <p className="text-xl font-mono font-bold text-amber-400 mt-1">
                  {(analysis.suggestedCompetitionLoss * 100).toFixed(1)}%
                </p>
              </div>
              <button
                onClick={() => onApplyCompetitionLoss(analysis.suggestedCompetitionLoss)}
                disabled={analysis.matchedCount === 0}
                className="mt-2 w-full py-1.5 px-3 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer"
              >
                Apply to Stress Test <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <p className="text-xs text-slate-300 bg-slate-950/70 border border-slate-800 rounded-xl p-3">
            {analysis.verdict}
          </p>

          {analysis.excluded.length > 0 && (
            <div className="text-xs bg-slate-950/50 border border-slate-800 rounded-xl p-3 space-y-1">
              <p className="text-slate-400 font-semibold flex items-center gap-1.5">
                <FilterX className="w-3.5 h-3.5 text-slate-500" /> Automatically Excluded Non-Comparable Offers:
              </p>
              {analysis.excluded.map((ex: any, i: number) => (
                <p key={i} className="text-slate-500">
                  • <span className="text-slate-300">{ex.competitor}</span> ({ex.offer}) — {ex.reason}
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
