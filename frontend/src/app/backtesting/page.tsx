"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowLeft, ChartNoAxesCombined, CircleAlert, Play, ShieldCheck } from "lucide-react";
import { backtestApi, marketDataApi, strategyApi, type BacktestCandle, type BacktestResult, type Strategy, type ZerodhaInstrument, type QuoteSnapshot } from "@/lib/api";

const sampleCloses = [
  100, 99, 98, 97, 96, 95, 94, 95, 96, 97, 98, 99,
  101, 103, 105, 107, 109, 111, 113, 115, 117, 119,
  118, 116, 114, 112, 110, 108, 106, 104, 102, 100,
];

const example = sampleCloses.map((close, index) => {
  const open = index === 0 ? close - 1 : sampleCloses[index - 1];
  const timestamp = new Date(Date.UTC(2026, 0, 5, 3, 45 + index * 5)).toISOString();
  return {
    timestamp,
    open,
    high: Math.max(open, close) + 1,
    low: Math.min(open, close) - 1,
    close,
  };
});

const pineExample = `//@version=6
strategy("EMA Crossover", overlay=true)
fast = ta.ema(close, 9)
slow = ta.ema(close, 21)
longSignal = ta.crossover(fast, slow)
shortSignal = ta.crossunder(fast, slow)
if longSignal
    strategy.entry("Long", strategy.long)
if shortSignal
    strategy.close("Long")
`;

const money = (value: number) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(value);

export default function BacktestingPage() {
  const [raw, setRaw] = useState(JSON.stringify(example, null, 2));
  const [symbolQuery, setSymbolQuery] = useState("");
  const [instruments, setInstruments] = useState<ZerodhaInstrument[]>([]);
  const [selectedInstrument, setSelectedInstrument] = useState<ZerodhaInstrument | null>(null);
  const [quote, setQuote] = useState<QuoteSnapshot | null>(null);
  const [loadingQuote, setLoadingQuote] = useState(false);
  const [fromDate, setFromDate] = useState("2026-12-01T09:15");
  const [toDate, setToDate] = useState("2026-12-31T15:30");
  const [interval, setInterval] = useState("5minute");
  const [loadingCandles, setLoadingCandles] = useState(false);
  const [usePineRuntime, setUsePineRuntime] = useState(true);
  const [pineSource, setPineSource] = useState(pineExample);
  const [savedStrategies, setSavedStrategies] = useState<Strategy[]>([]);
  const [selectedStrategyId, setSelectedStrategyId] = useState("");
  const [loadingStrategy, setLoadingStrategy] = useState(false);
  const [fastEma, setFastEma] = useState(9);
  const [slowEma, setSlowEma] = useState(21);
  const [stopLoss, setStopLoss] = useState(1);
  const [takeProfit, setTakeProfit] = useState(2);
  const [capital, setCapital] = useState(100000);
  const [numberOfLots, setNumberOfLots] = useState(1);
  const [lotSize, setLotSize] = useState(1);
  const quantity = numberOfLots * lotSize;
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<BacktestResult | null>(null);

  useEffect(() => {
    strategyApi.list().then(setSavedStrategies).catch(e => setError(e instanceof Error ? e.message : "Unable to load saved strategies."));
  }, []);

  async function loadSavedStrategy(id: string) {
    setSelectedStrategyId(id);
    if (!id) return;
    setLoadingStrategy(true); setError(""); setResult(null);
    try {
      const detail = await strategyApi.get(id);
      if (!detail.latest_version?.pine_source) throw new Error("Selected strategy has no saved Pine source version.");
      setPineSource(detail.latest_version.pine_source);
      setUsePineRuntime(true);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load strategy source."); }
    finally { setLoadingStrategy(false); }
  }

  async function searchSymbols() {
    const query = symbolQuery.trim();
    setError("");
    setInstruments([]);
    if (query.length < 2) {
      setError("Enter at least 2 characters to search Zerodha instruments.");
      return;
    }
    try { setInstruments(await marketDataApi.searchInstruments(query)); }
    catch (e) { setError(e instanceof Error ? e.message : "Zerodha instrument search failed."); }
  }

  async function loadQuote() {
    if (!selectedInstrument) return;
    setLoadingQuote(true);
    setError("");
    try {
      setQuote(await marketDataApi.quote(selectedInstrument.tradingsymbol, selectedInstrument.exchange));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to fetch live quote.");
    } finally {
      setLoadingQuote(false);
    }
  }

  async function loadHistorical() {
    if (!selectedInstrument) { setError("Select an NSE instrument first."); return; }
    const from = new Date(fromDate);
    const to = new Date(toDate);
    if (Number.isNaN(from.getTime()) || Number.isNaN(to.getTime()) || from >= to) {
      setError("Choose a valid date range; the start must be earlier than the end.");
      return;
    }
    if (to.getTime() - from.getTime() > 365 * 24 * 60 * 60 * 1000) {
      setError("Zerodha historical requests are limited to 365 days.");
      return;
    }
    setLoadingCandles(true); setError("");
    try {
      const data = await marketDataApi.historical(selectedInstrument.instrument_token, fromDate.replace("T", " ") + ":00+05:30", toDate.replace("T", " ") + ":00+05:30", interval);
      if (data.candles.length < 3) throw new Error("Zerodha returned fewer than 3 candles for this range.");
      setRaw(JSON.stringify(data.candles.map(({timestamp,open,high,low,close,volume})=>({timestamp,open,high,low,close,volume})), null, 2));
      setMessageForData(`${selectedInstrument.tradingsymbol}: loaded ${data.candles.length} ${interval} candles from Zerodha.`);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load historical candles."); }
    finally { setLoadingCandles(false); }
  }

  const [dataMessage, setMessageForData] = useState("");

  async function run() {
    setRunning(true); setError(""); setResult(null);
    try {
      const candles = JSON.parse(raw) as BacktestCandle[];
      if (!Array.isArray(candles)) throw new Error("Candle input must be a JSON array.");
      if (usePineRuntime) {
        const pine = await backtestApi.runPine({ pine_source: pineSource, candles, stop_loss_pct: stopLoss, take_profit_pct: takeProfit, initial_capital: capital, quantity });
        setResult({ engine: pine.runtime, mode: "Pine subset · paper", total_trades: pine.total_trades, winning_trades: pine.winning_trades, losing_trades: pine.losing_trades, win_rate_pct: pine.win_rate_pct, net_pnl: pine.net_pnl, ending_capital: pine.ending_capital, max_drawdown_pct: pine.max_drawdown_pct, trades: pine.trades });
      } else {
        const output = await backtestApi.run({ candles, fast_ema: fastEma, slow_ema: slowEma, stop_loss_pct: stopLoss, take_profit_pct: takeProfit, initial_capital: capital, quantity });
        setResult(output);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Backtest request failed.");
    } finally { setRunning(false); }
  }

  return (
    <main className="min-h-screen bg-[#090d16] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0c1220] px-5 py-4">
        <div className="flex items-center gap-3"><Link href="/" className="rounded-lg p-2 text-slate-400 hover:bg-white/5"><ArrowLeft size={18}/></Link><div><p className="text-xs text-slate-500">RESEARCH / SIMULATION</p><h1 className="text-xl font-semibold">Backtesting Lab</h1></div></div>
        <span className="inline-flex items-center gap-2 rounded-full border border-emerald-400/20 bg-emerald-400/5 px-3 py-2 text-xs text-emerald-200"><ShieldCheck size={14}/> Paper simulation only</span>
      </header>
      <div className="mx-auto max-w-7xl space-y-5 p-5 md:p-8">
        <div className="rounded-xl border border-amber-400/20 bg-amber-400/5 p-4 text-sm leading-6 text-amber-100/80">
          <strong className="text-amber-200">Engine v2 · GOLD WAVE PRO v3.0 + EMA subset</strong><br/>
          Pine mode supports the documented GOLD WAVE PRO v3.0 indicator and legacy EMA subset in a paper simulator. For GOLD, select an MCX GOLD futures contract (not NSE gold-company shares). VWAP requires non-zero historical volume. Sample candles are illustrative only.
        </div>
        <section className="rounded-2xl border border-white/10 bg-[#111827] p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div><h2 className="font-semibold">Zerodha historical data</h2><p className="mt-1 text-xs text-slate-500">Search NSE/BSE spot indices, NSE shares, NFO/BFO index futures and MCX commodity futures automatically. Index futures are listed first when available, with actual contract lot sizes.</p></div><span className="text-xs text-slate-500">Read-only market data</span></div>
          <div className="grid gap-3 md:grid-cols-[1fr_auto]"><input value={symbolQuery} onChange={e=>setSymbolQuery(e.target.value)} onKeyDown={e=>{if(e.key==="Enter") void searchSymbols();}} placeholder="Search NIFTY 50, BANK NIFTY, SENSEX, RELIANCE, GOLD" className="rounded-lg border border-white/10 bg-[#090d16] px-3 py-2.5 text-sm outline-none focus:border-blue-400/50"/><button onClick={searchSymbols} className="rounded-lg border border-blue-400/30 px-4 py-2 text-sm text-blue-200 hover:bg-blue-400/10">Search instruments</button></div>
          {instruments.length>0 && <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{instruments.map(item=><button key={item.instrument_token} onClick={()=>{setSelectedInstrument(item);setLotSize(Math.max(1, item.lot_size || 1));setNumberOfLots(1);setInstruments([]);}} className={"rounded-lg border p-3 text-left "+(selectedInstrument?.instrument_token===item.instrument_token?"border-blue-400/50 bg-blue-400/10":"border-white/10 bg-[#090d16] hover:border-white/20")}><span className="block text-sm font-semibold">{item.tradingsymbol}</span><span className="mt-1 block text-xs text-slate-500">{item.name} · {item.exchange} · {item.instrument_type ?? "Instrument"}</span></button>)}</div>}
          {selectedInstrument && <div className="mt-3 rounded-lg border border-emerald-400/20 bg-emerald-400/5 p-3"><div className="flex flex-wrap items-center justify-between gap-3 text-xs text-emerald-200"><span>Selected: {selectedInstrument.tradingsymbol} · Token resolved automatically</span><div className="flex gap-3"><button onClick={()=>void loadQuote()} disabled={loadingQuote} className="font-semibold underline disabled:opacity-50">{loadingQuote ? "Fetching quote…" : "Fetch live quote"}</button><button onClick={()=>{setSelectedInstrument(null);setQuote(null);setLotSize(1);setNumberOfLots(1);}} className="underline">Clear</button></div></div>{quote && <div className="mt-3 grid grid-cols-2 gap-2 border-t border-emerald-400/10 pt-3 sm:grid-cols-4"><div><p className="text-[10px] text-slate-500">Last price</p><p className="mt-1 text-lg font-semibold text-slate-100">₹{quote.last_price.toFixed(2)}</p></div><div><p className="text-[10px] text-slate-500">Day high / low</p><p className="mt-1 text-sm text-slate-100">{quote.ohlc.high?.toFixed(2) ?? "—"} / {quote.ohlc.low?.toFixed(2) ?? "—"}</p></div><div><p className="text-[10px] text-slate-500">Volume</p><p className="mt-1 text-sm text-slate-100">{quote.volume.toLocaleString("en-IN")}</p></div><div><p className="text-[10px] text-slate-500">Last trade time</p><p className="mt-1 text-xs text-slate-100">{quote.last_trade_time ?? "Not supplied"}</p></div></div>}</div>}
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><label className="text-xs text-slate-400">From (IST)<input type="datetime-local" value={fromDate} onChange={e=>setFromDate(e.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2 text-sm text-slate-200"/></label><label className="text-xs text-slate-400">To (IST)<input type="datetime-local" value={toDate} onChange={e=>setToDate(e.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2 text-sm text-slate-200"/></label><label className="text-xs text-slate-400">Interval<select value={interval} onChange={e=>setInterval(e.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2 text-sm text-slate-200">{["minute","3minute","5minute","10minute","15minute","30minute","60minute","day"].map(x=><option key={x} value={x}>{x}</option>)}</select></label><div className="flex items-end"><button onClick={loadHistorical} disabled={!selectedInstrument||loadingCandles} className="w-full rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold hover:bg-emerald-500 disabled:opacity-50">{loadingCandles?"Loading candles...":"Fetch historical candles"}</button></div></div>
          {dataMessage && <p className="mt-3 text-xs text-emerald-300">{dataMessage}</p>}
        </section>
        <section className="rounded-2xl border border-white/10 bg-[#111827] p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div><h2 className="font-semibold">Pine Script source</h2><p className="mt-1 text-xs text-slate-500">Select a saved strategy or edit/paste its source.</p></div>
            <label className="flex items-center gap-2 text-xs text-blue-200"><input type="checkbox" checked={usePineRuntime} onChange={e=>setUsePineRuntime(e.target.checked)} /> Run Pine subset</label>
          </div>
          <div className="mb-3 flex flex-wrap items-center gap-3"><label className="text-xs text-slate-400">Saved strategy<select value={selectedStrategyId} onChange={e=>void loadSavedStrategy(e.target.value)} disabled={loadingStrategy} className="ml-2 rounded-lg border border-white/10 bg-[#090d16] px-3 py-2 text-sm text-slate-200"><option value="">Use editor source</option>{savedStrategies.map(item=><option key={item.id} value={item.id}>{item.name} · {item.status}</option>)}</select></label>{loadingStrategy && <span className="text-xs text-blue-300">Loading latest version…</span>}</div>
          <textarea value={pineSource} onChange={e=>setPineSource(e.target.value)} spellCheck={false} disabled={!usePineRuntime} className="min-h-[230px] w-full rounded-xl border border-white/10 bg-[#090d16] p-4 font-mono text-xs leading-6 text-slate-200 outline-none focus:border-blue-400/50 disabled:opacity-40"/>
          <p className="mt-2 text-xs text-slate-500">Supported Pine subset: GOLD WAVE PRO v3.0 indicator() with EMA, Wilder RSI/ATR, DMI/ADX, session VWAP and ATR-based SL/T1/T2; visual plots, dashboard and alerts are ignored. Legacy two-EMA strategy subset remains available when Pine mode is disabled.</p>
        </section>
        <section className="grid gap-5 xl:grid-cols-[1.4fr_.8fr]">
          <article className="rounded-2xl border border-white/10 bg-[#111827] p-5">
            <div className="mb-3 flex items-center justify-between"><h2 className="font-semibold">Historical candle data</h2><span className="text-xs text-slate-500">JSON · OHLC</span></div>
            <p className="mb-3 text-xs leading-5 text-slate-500">Paste an array of candles with timestamp, open, high, low and close. Timestamps must be strictly increasing. Legacy EMA mode needs at least 3 candles. GOLD WAVE mode needs at least 3× its longest indicator length (150 candles for default settings) and valid non-zero volume when VWAP is enabled.</p>
            <textarea value={raw} onChange={e=>setRaw(e.target.value)} spellCheck={false} className="min-h-[330px] w-full resize-y rounded-xl border border-white/10 bg-[#090d16] p-4 font-mono text-xs leading-6 text-slate-200 outline-none focus:border-blue-400/50"/>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3"><span className="text-xs text-slate-500">Sample candles are illustrative only; use Zerodha historical data for market-based testing.</span><button onClick={run} disabled={running} className="inline-flex items-center gap-2 rounded-lg bg-blue-500 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-400 disabled:opacity-50"><Play size={15}/>{running ? "Running..." : "Run backtest"}</button></div>
          </article>
          <article className="rounded-2xl border border-white/10 bg-[#111827] p-5">
            <h2 className="mb-4 font-semibold">Simulation settings</h2>
            <div className="grid grid-cols-2 gap-3">
              {[
                {label:"Fast EMA",value:fastEma,set:setFastEma,min:2},
                {label:"Slow EMA",value:slowEma,set:setSlowEma,min:3},
                {label:"Stop loss %",value:stopLoss,set:setStopLoss,min:.01},
                {label:"Take profit %",value:takeProfit,set:setTakeProfit,min:.01},
                {label:"Number of lots",value:numberOfLots,set:setNumberOfLots,min:1},
                {label:"Initial capital ₹",value:capital,set:setCapital,min:1},
              ].map(field=><label key={field.label} className="block"><span className="mb-2 block text-xs text-slate-400">{field.label}</span><input type="number" min={field.min} step={field.label === "Number of lots" ? 1 : "any"} value={field.value} onChange={e=>field.set(field.label === "Number of lots" ? Math.max(1, Math.floor(Number(e.target.value) || 1)) : Number(e.target.value))} className="w-full rounded-lg border border-white/10 bg-[#090d16] px-3 py-2.5 text-sm outline-none focus:border-blue-400/50"/></label>)}
            </div>
            <div className="mt-3 grid grid-cols-2 gap-3">
              <div className="rounded-lg border border-white/5 bg-[#0c1220] p-3">
                <p className="text-xs text-slate-400">Contract lot size</p>
                <p className="mt-1 text-sm font-semibold text-slate-100">{lotSize.toLocaleString("en-IN")}</p>
                <p className="mt-1 text-[10px] text-slate-500">{selectedInstrument ? "From Zerodha instrument master" : "1 share/unit until an instrument is selected"}</p>
              </div>
              <div className="rounded-lg border border-blue-400/20 bg-blue-400/5 p-3">
                <p className="text-xs text-blue-200">Total quantity</p>
                <p className="mt-1 text-sm font-semibold text-slate-100">{quantity.toLocaleString("en-IN")}</p>
                <p className="mt-1 text-[10px] text-slate-500">{numberOfLots} lot(s) × {lotSize}</p>
              </div>
            </div>
            <div className="mt-5 rounded-xl border border-white/5 bg-[#0c1220] p-3 text-xs leading-5 text-slate-500">Execution model: GOLD WAVE signals enter at the signal candle close; SL/T1/T2 checks begin on the next candle, with SL priority and T2 before T1. T1 is a terminal exit, matching the supplied indicator. Brokerage, taxes, slippage and market impact are not included. Legacy EMA mode uses its separate next-candle-open model.</div>
          </article>
        </section>
        {error && <div role="alert" className="flex items-center gap-2 rounded-xl border border-rose-400/20 bg-rose-400/5 p-4 text-sm text-rose-200"><CircleAlert size={16}/>{error}</div>}
        {result && <>
          <section className="rounded-2xl border border-white/10 bg-[#111827] p-5">
            <div className="mb-4 flex items-center gap-2"><ChartNoAxesCombined size={18} className="text-blue-300"/><h2 className="font-semibold">Backtest results</h2><span className="ml-auto text-[11px] text-slate-500">{result.engine}</span></div>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {[["Net P&L",money(result.net_pnl)],["Ending capital",money(result.ending_capital)],["Win rate",result.win_rate_pct.toFixed(2)+"%"],["Max drawdown",result.max_drawdown_pct.toFixed(2)+"%"],["Total trades",String(result.total_trades)],["Winning trades",String(result.winning_trades)],["Losing trades",String(result.losing_trades)],["Mode",result.mode]].map(([label,value])=><div key={label} className="rounded-xl border border-white/5 bg-[#0c1220] p-4"><p className="text-xs text-slate-500">{label}</p><p className="mt-2 text-xl font-semibold tabular-nums">{value}</p></div>)}
            </div>
          </section>
          <section className="overflow-hidden rounded-2xl border border-white/10 bg-[#111827]">
            <div className="border-b border-white/10 p-5"><h2 className="font-semibold">Trade ledger</h2><p className="mt-1 text-xs text-slate-500">Simulated trades returned by the backend</p></div>
            {result.trades.length === 0 ? <p className="p-5 text-sm text-slate-500">No trades were generated for this candle series.</p> : <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-xs"><thead className="bg-[#0c1220] text-slate-500"><tr>{["Side","Entry time","Exit time","Entry","Exit","P&L","Exit reason"].map(x=><th key={x} className="px-4 py-3 font-medium">{x}</th>)}</tr></thead><tbody>{result.trades.map((trade,index)=><tr key={trade.entry_time+"-"+index} className="border-t border-white/5 text-slate-300"><td className="px-4 py-3">{trade.side}</td><td className="px-4 py-3">{trade.entry_time}</td><td className="px-4 py-3">{trade.exit_time}</td><td className="px-4 py-3 tabular-nums">{trade.entry_price.toFixed(2)}</td><td className="px-4 py-3 tabular-nums">{trade.exit_price.toFixed(2)}</td><td className={"px-4 py-3 font-semibold tabular-nums "+(trade.pnl >= 0 ? "text-emerald-300" : "text-rose-300")}>{money(trade.pnl)}</td><td className="px-4 py-3">{trade.exit_reason}</td></tr>)}</tbody></table></div>}
          </section>
        </>}
      </div>
    </main>
  );
}
