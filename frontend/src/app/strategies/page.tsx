"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { BookOpen, Code2, FilePlus2, Pencil, RefreshCw, Trash2 } from "lucide-react";
import { Strategy, strategyApi } from "@/lib/api";

const starter = `//@version=6
strategy("EMA Crossover Starter", overlay=true, initial_capital=100000)

fastLength = input.int(9, "Fast EMA", minval=1)
slowLength = input.int(21, "Slow EMA", minval=1)

fastEMA = ta.ema(close, fastLength)
slowEMA = ta.ema(close, slowLength)

longCondition = ta.crossover(fastEMA, slowEMA)
exitCondition = ta.crossunder(fastEMA, slowEMA)

if longCondition
    strategy.entry("Long", strategy.long)

if exitCondition
    strategy.close("Long")

plot(fastEMA, "Fast EMA")
plot(slowEMA, "Slow EMA")
`;

export default function StrategiesPage() {
  const [items, setItems] = useState<Strategy[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try { setItems(await strategyApi.list()); setError(""); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to load strategies"); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function createStrategy() {
    setBusy(true); setError("");
    try {
      const created = await strategyApi.create({
        name: "New Pine Strategy",
        description: "My Pine Script strategy",
        pine_source: starter,
      });
      window.location.href = `/editor/${created.id}`;
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to create strategy"); }
    finally { setBusy(false); }
  }

  async function archive(id: string, name: string) {
    if (!window.confirm(`Delete strategy "${name}"? It will be archived; historical versions remain stored.`)) return;
    try { await strategyApi.archive(id); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to delete strategy"); }
  }

  return (
    <main className="min-h-screen bg-[#090d16] p-5 text-slate-100 md:p-8">
      <div className="mx-auto max-w-6xl">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div><Link href="/" className="text-xs text-slate-500 hover:text-blue-300">← Dashboard</Link><h1 className="mt-3 text-3xl font-semibold">My Strategies</h1><p className="mt-2 text-sm text-slate-400">Create and manage your Pine Script strategy versions.</p></div>
          <button onClick={createStrategy} disabled={busy} className="inline-flex items-center gap-2 rounded-xl bg-blue-500 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-400 disabled:opacity-50"><FilePlus2 size={16}/>{busy ? "Creating..." : "New Strategy"}</button>
        </div>
        {error && <div role="alert" className="mb-5 rounded-xl border border-rose-400/20 bg-rose-400/10 p-3 text-sm text-rose-200">{error}</div>}
        <div className="mb-5 flex items-center justify-between text-xs text-slate-500"><span>{items.length} saved strategies</span><button onClick={() => void load()} className="inline-flex items-center gap-2 hover:text-slate-200"><RefreshCw size={13}/> Refresh</button></div>
        {loading ? <div className="rounded-2xl border border-white/10 bg-[#111827] p-10 text-center text-sm text-slate-400">Loading strategies...</div> :
          items.length === 0 ? <div className="rounded-2xl border border-dashed border-white/15 bg-[#111827]/60 p-12 text-center"><BookOpen className="mx-auto text-slate-500" size={30}/><h2 className="mt-4 font-medium">No strategies yet</h2><p className="mt-2 text-sm text-slate-500">Create your first Pine Script strategy to open the editor.</p><button onClick={createStrategy} disabled={busy} className="mt-5 rounded-lg bg-blue-500 px-4 py-2 text-sm font-medium hover:bg-blue-400 disabled:opacity-50">Create your first strategy</button></div> :
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{items.map((item) => <article key={item.id} className="rounded-2xl border border-white/10 bg-[#111827] p-5"><div className="flex items-start justify-between gap-3"><div className="rounded-xl bg-blue-400/10 p-2 text-blue-300"><Code2 size={19}/></div><span className="rounded-full bg-slate-700/50 px-2.5 py-1 text-[10px] uppercase tracking-wide text-slate-300">{item.status}</span></div><h2 className="mt-5 truncate font-semibold">{item.name}</h2><p className="mt-2 line-clamp-2 min-h-10 text-sm text-slate-500">{item.description || "No description"}</p><p className="mt-4 text-[11px] text-slate-600">Updated {new Date(item.updated_at).toLocaleString()}</p><div className="mt-5 flex items-center justify-between border-t border-white/10 pt-4"><Link href={`/editor/${item.id}`} className="inline-flex items-center gap-2 text-sm text-blue-300 hover:text-blue-200"><Pencil size={14}/> Open Editor</Link><button onClick={() => void archive(item.id, item.name)} aria-label={`Delete ${item.name}`} className="rounded-lg p-2 text-slate-500 hover:bg-rose-400/10 hover:text-rose-300"><Trash2 size={15}/></button></div></article>)}</div>
        }
      </div>
    </main>
  );
}
