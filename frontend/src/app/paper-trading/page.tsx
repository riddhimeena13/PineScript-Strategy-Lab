"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, RefreshCw, ShieldCheck, TrendingUp, Wallet } from "lucide-react";
import { marketDataApi, paperTradingApi, type PaperPosition, type PaperSummary, type PaperStreamStatus } from "@/lib/api";

const money = (value: string | number) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(Number(value));
const numberOrNull = (value: string) => value.trim() === "" ? null : Number(value);

export default function PaperTradingPage() {
  const [symbol, setSymbol] = useState("RELIANCE");
  const [side, setSide] = useState<"LONG" | "SHORT">("LONG");
  const [quantity, setQuantity] = useState("1");
  const [entryPrice, setEntryPrice] = useState("");
  const [stopLoss, setStopLoss] = useState("");
  const [takeProfit, setTakeProfit] = useState("");
  const [quotePrice, setQuotePrice] = useState<number | null>(null);
  const [summary, setSummary] = useState<PaperSummary | null>(null);
  const [streamStatus, setStreamStatus] = useState<PaperStreamStatus | null>(null);
  const [positions, setPositions] = useState<PaperPosition[]>([]);
  const [filter, setFilter] = useState<"all" | "open" | "closed">("all");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [s, p] = await Promise.all([
        paperTradingApi.summary(),
        paperTradingApi.positions(filter === "all" ? undefined : filter),
      ]);
      setSummary(s);
      setPositions(p);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load paper trading records.");
    }
  }, [filter]);

  useEffect(() => { void refresh(); }, [refresh]);

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const status = await paperTradingApi.streamStatus();
        if (active) setStreamStatus(status);
        await refresh();
      } catch {
        // Keep the last known dashboard state while the API is temporarily unavailable.
      }
    };
    void poll();
    const timer = window.setInterval(() => void poll(), 3000);
    return () => { active = false; window.clearInterval(timer); };
  }, [refresh]);

  async function fetchQuote() {
    setBusy(true); setError(""); setNotice("");
    try {
      const quote = await marketDataApi.quote(symbol.trim().toUpperCase());
      setQuotePrice(quote.last_price);
      setEntryPrice(String(quote.last_price));
      setNotice(`Zerodha quote received for ${quote.tradingsymbol}. This is a one-time snapshot.`);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to fetch Zerodha quote."); }
    finally { setBusy(false); }
  }

  async function openPosition() {
    setBusy(true); setError(""); setNotice("");
    try {
      await paperTradingApi.open({
        symbol: symbol.trim().toUpperCase(), side, quantity: Number(quantity),
        entry_price: Number(entryPrice), stop_loss: numberOrNull(stopLoss),
        take_profit: numberOrNull(takeProfit),
      });
      setNotice("Paper position saved to PostgreSQL.");
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to open paper position."); }
    finally { setBusy(false); }
  }

  async function markQuote() {
    if (quotePrice === null) { setError("Fetch a Zerodha quote first."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const changed = await paperTradingApi.mark(symbol.trim().toUpperCase(), quotePrice);
      setNotice(`Price marked on ${changed.length} open position(s). SL/Target checks were applied to this snapshot.`);
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to mark paper positions."); }
    finally { setBusy(false); }
  }

  async function closePosition(position: PaperPosition) {
    const price = Number(position.last_price);
    if (!Number.isFinite(price) || price <= 0) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await paperTradingApi.close(position.id, price);
      setNotice(`${position.symbol} paper position closed at ${money(price)}.`);
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to close paper position."); }
    finally { setBusy(false); }
  }

  return (
    <main className="min-h-screen bg-[#090d16] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0c1220] px-5 py-4">
        <div className="flex items-center gap-3"><Link href="/" className="rounded-lg p-2 text-slate-400 hover:bg-white/5"><ArrowLeft size={18}/></Link><div><p className="text-xs text-slate-500">EXECUTION / SIMULATOR</p><h1 className="text-xl font-semibold">Paper Trading</h1></div></div>
        <span className="inline-flex items-center gap-2 rounded-full border border-emerald-400/20 bg-emerald-400/5 px-3 py-2 text-xs text-emerald-200"><ShieldCheck size={14}/> Virtual orders only</span>
      </header>
      <div className="mx-auto max-w-7xl space-y-5 p-5 md:p-8">
        <div className={`rounded-xl border p-4 text-sm leading-6 ${streamStatus?.connected ? "border-emerald-400/20 bg-emerald-400/5 text-emerald-100/90" : "border-amber-400/20 bg-amber-400/5 text-amber-100/80"}`}>
          {streamStatus?.connected ? (
            <>
              <p className="font-semibold">Live Zerodha WebSocket streaming is active.</p>
              <p>Subscribed symbols: {streamStatus.subscribed_symbols.length ? streamStatus.subscribed_symbols.join(", ") : "None"} · Last tick: {streamStatus.last_tick_at ? new Date(streamStatus.last_tick_at).toLocaleTimeString("en-IN") : "Waiting for first tick"}.</p>
              <p>Paper positions and P&amp;L update automatically from live ticks. SL/Target checks run on incoming ticks. No broker order is placed; this is paper-only.</p>
            </>
          ) : (
            <>
              <p className="font-semibold">Live WebSocket is not connected.</p>
              <p>Paper positions remain virtual. {streamStatus?.last_error ? `Last error: ${streamStatus.last_error}` : "Check the Zerodha session and backend connection. Automatic live price updates are currently unavailable."}</p>
            </>
          )}
        </div>
        {summary && <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {[
            ["Open positions", String(summary.open_positions)],
            ["Closed positions", String(summary.closed_positions)],
            ["Realized P&L", money(summary.realized_pnl)],
            ["Unrealized P&L", money(summary.unrealized_pnl)],
          ].map(([label,value])=><article key={label} className="rounded-2xl border border-white/10 bg-[#111827] p-4"><p className="text-xs text-slate-500">{label}</p><p className="mt-2 text-xl font-semibold tabular-nums">{value}</p></article>)}
        </section>}
        <section className="grid gap-5 xl:grid-cols-[.85fr_1.15fr]">
          <article className="rounded-2xl border border-white/10 bg-[#111827] p-5">
            <div className="mb-4 flex items-center gap-2"><TrendingUp size={18} className="text-blue-300"/><h2 className="font-semibold">Open virtual position</h2></div>
            <div className="grid grid-cols-2 gap-3">
              <label className="col-span-2 text-xs text-slate-400">NSE symbol<input value={symbol} onChange={e=>setSymbol(e.target.value.toUpperCase())} className="mt-2 w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2.5 text-sm text-slate-100"/></label>
              <div className="col-span-2 flex flex-wrap items-center gap-2"><button onClick={()=>void fetchQuote()} disabled={busy||!symbol.trim()} className="rounded-lg border border-blue-400/30 px-3 py-2 text-xs text-blue-200 disabled:opacity-50">{busy?"Please wait…":"Fetch Zerodha quote"}</button>{quotePrice!==null&&<span className="text-xs text-emerald-300">LTP snapshot: {money(quotePrice)}</span>}</div>
              <label className="text-xs text-slate-400">Direction<select value={side} onChange={e=>setSide(e.target.value as "LONG"|"SHORT")} className="mt-2 w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2.5 text-sm"><option value="LONG">LONG / Buy</option><option value="SHORT">SHORT / Sell</option></select></label>
              <label className="text-xs text-slate-400">Quantity<input type="number" min="0.000001" step="any" value={quantity} onChange={e=>setQuantity(e.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2.5 text-sm"/></label>
              {[
                ["Entry price",entryPrice,setEntryPrice],
                ["Stop loss (optional)",stopLoss,setStopLoss],
                ["Take profit (optional)",takeProfit,setTakeProfit],
              ].map(([label,value,setter])=><label key={label as string} className="text-xs text-slate-400">{label as string}<input type="number" min="0.000001" step="any" value={value as string} onChange={e=>(setter as (v:string)=>void)(e.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2.5 text-sm"/></label>)}
            </div>
            <button onClick={()=>void openPosition()} disabled={busy||!symbol.trim()||Number(quantity)<=0||Number(entryPrice)<=0} className="mt-4 w-full rounded-lg bg-blue-500 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-400 disabled:opacity-50">Create paper position</button>
            <div className="mt-4 rounded-lg border border-white/5 bg-[#0c1220] p-3 text-xs leading-5 text-slate-500">Use a quote snapshot to prefill the entry. Verify quantity and protection levels before saving. Positions are virtual and do not reserve funds.</div>
          </article>
          <article className="rounded-2xl border border-white/10 bg-[#111827] p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-2"><Wallet size={18} className="text-emerald-300"/><h2 className="font-semibold">Position book</h2></div><div className="flex gap-2"><select value={filter} onChange={e=>setFilter(e.target.value as "all"|"open"|"closed")} className="rounded-lg border border-white/10 bg-[#090d16] px-3 py-2 text-xs"><option value="all">All positions</option><option value="open">Open</option><option value="closed">Closed</option></select><button onClick={()=>void refresh()} className="rounded-lg border border-white/10 p-2 text-slate-400 hover:text-white" aria-label="Refresh positions"><RefreshCw size={15}/></button></div></div>
            <div className="mb-3 flex flex-wrap items-center gap-2"><span className="text-xs text-slate-500">Latest one-time quote for selected symbol:</span><button onClick={()=>void markQuote()} disabled={busy||quotePrice===null} className="rounded-lg border border-emerald-400/20 px-3 py-2 text-xs text-emerald-200 disabled:opacity-40">Apply quote + check SL/Target</button></div>
            {positions.length===0?<p className="rounded-xl border border-dashed border-white/10 p-8 text-center text-sm text-slate-500">No paper positions yet.</p>:<div className="space-y-2">{positions.map(p=><div key={p.id} className="rounded-xl border border-white/10 bg-[#0c1220] p-3"><div className="flex flex-wrap items-start justify-between gap-3"><div><div className="flex items-center gap-2"><strong className="text-sm">{p.symbol}</strong><span className={`rounded-full px-2 py-0.5 text-[10px] ${p.side==="LONG"?"bg-emerald-400/10 text-emerald-300":"bg-rose-400/10 text-rose-300"}`}>{p.side}</span><span className="text-[10px] text-slate-500">{p.status}</span></div><p className="mt-2 text-xs text-slate-500">Qty {p.quantity} · Entry {money(p.entry_price)} · Last {money(p.last_price)}</p><p className="mt-1 text-xs text-slate-500">SL {p.stop_loss?money(p.stop_loss):"—"} · Target {p.take_profit?money(p.take_profit):"—"}</p></div><div className="text-right"><p className={`text-sm font-semibold ${Number(p.realized_pnl??p.unrealized_pnl)>=0?"text-emerald-300":"text-rose-300"}`}>{money(p.realized_pnl??p.unrealized_pnl)}</p><p className="mt-1 text-[10px] text-slate-500">{p.exit_reason??(p.status==="open"?"Unrealized P&L":"Closed")}</p>{p.status==="open"&&<button onClick={()=>void closePosition(p)} disabled={busy} className="mt-2 text-xs text-blue-300 underline disabled:opacity-40">Close at last price</button>}</div></div></div>)}</div>}
          </article>
        </section>
        {error&&<p role="alert" className="rounded-xl border border-rose-400/20 bg-rose-400/5 p-3 text-sm text-rose-200">{error}</p>}
        {notice&&<p className="rounded-xl border border-emerald-400/20 bg-emerald-400/5 p-3 text-sm text-emerald-200">{notice}</p>}
      </div>
    </main>
  );
}
