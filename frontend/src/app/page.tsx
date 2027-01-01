"use client";

import Link from "next/link";
import {
  Activity, BarChart3, BookOpen, Cable, ChartNoAxesCombined, ChevronRight,
  CircleHelp, Code2, LayoutDashboard, Radio, ScanSearch, Settings2, ShieldCheck, Wallet,
} from "lucide-react";

const navigation = [
  { label: "Dashboard", icon: LayoutDashboard, active: true },
  { label: "My Strategies", icon: BookOpen, href: "/strategies" },
  { label: "Pine Editor", icon: Code2, href: "/strategies" },
  { label: "Backtesting Lab", icon: ChartNoAxesCombined, href: "/backtesting" },
  { label: "Live Paper Trading", icon: Radio, href: "/paper-trading" },
  { label: "Stock Scanner", icon: ScanSearch },
  { label: "Analytics", icon: BarChart3 },
  { label: "Zerodha Connection", icon: Cable, href: "/settings/zerodha" },
  { label: "Global Settings", icon: Settings2 },
];
const cards = [
  { label: "Strategy Management", value: "Ready", note: "Create and version strategies", icon: Code2 },
  { label: "Pine Source Validation", value: "Ready", note: "Supported syntax checks", icon: ShieldCheck },
  { label: "Backtesting", value: "Ready", note: "EMA and supported Pine subset", icon: ChartNoAxesCombined },
  { label: "Paper Trading", value: "Ready", note: "Persistent virtual positions", icon: Wallet },
];
const readiness = [
  ["Strategy CRUD and immutable versions", "Implemented"],
  ["Monaco Pine editor and source validation", "Implemented"],
  ["EMA and supported Pine-subset backtests", "Implemented"],
  ["Zerodha OAuth and encrypted session storage", "Implemented"],
  ["Zerodha historical market-data access", "Credential required"],
  ["Persistent paper positions, SL/Target and P&L", "Implemented"],\n  ["Continuous live streaming", "Planned"],
  ["Scanner and analytics workflows", "Planned"],
];

export default function DashboardPage() {
  return (
    <main className="min-h-screen md:flex">
      <aside className="w-full border-b border-white/10 bg-[#0c1220] p-5 md:min-h-screen md:w-64 md:border-b-0 md:border-r">
        <div className="mb-8 flex items-center gap-3">
          <div className="rounded-xl bg-blue-500/15 p-2 text-blue-300"><ChartNoAxesCombined size={22} /></div>
          <div><p className="font-semibold tracking-tight">PineScript Lab</p><p className="text-xs text-slate-500">Strategy Terminal</p></div>
        </div>
        <p className="mb-3 text-[10px] font-semibold uppercase tracking-[.18em] text-slate-500">Workspace</p>
        <nav className="grid grid-cols-2 gap-1 md:grid-cols-1">
          {navigation.map(({ label, icon: Icon, active, href }) => {
            const classes = `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${active ? "bg-blue-500/15 text-blue-200" : "text-slate-400 hover:bg-white/5 hover:text-slate-200"}`;
            const content = <><Icon size={16} /><span>{label}</span>{active && <ChevronRight className="ml-auto" size={15} />}</>;
            return href ? <Link key={label} href={href} className={classes}>{content}</Link> : <div key={label} className={classes}>{content}</div>;
          })}
        </nav>
        <div className="mt-8 rounded-xl border border-emerald-400/15 bg-emerald-400/5 p-3">
          <div className="flex items-center gap-2 text-xs font-medium text-emerald-300"><ShieldCheck size={15} /> Paper-only safety</div>
          <p className="mt-2 text-xs leading-5 text-slate-400">Real broker order placement is not implemented. Backtests and research remain separate from live trading.</p>
        </div>
      </aside>
      <section className="min-w-0 flex-1 p-5 md:p-8">
        <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div><p className="text-xs text-slate-500">WORKSPACE / OVERVIEW</p><h1 className="mt-2 text-2xl font-semibold tracking-tight md:text-3xl">Dashboard</h1><p className="mt-1 text-sm text-slate-400">Strategy research, Pine validation and historical backtesting.</p></div>
          <div className="rounded-full border border-amber-400/20 bg-amber-400/10 px-3 py-2 text-xs text-amber-200">Local development · Integration testing</div>
        </header>
        <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {cards.map(({ label, value, note, icon: Icon }) => (
            <article key={label} className="rounded-2xl border border-white/10 bg-[#111827]/90 p-5">
              <div className="flex items-center justify-between text-slate-400"><span className="text-sm">{label}</span><Icon size={18} /></div>
              <p className="mt-5 text-2xl font-semibold tabular-nums">{value}</p><p className="mt-2 text-xs text-slate-500">{note}</p>
            </article>
          ))}
        </div>
        <div className="grid gap-4 xl:grid-cols-[1.5fr_1fr]">
          <article className="rounded-2xl border border-white/10 bg-[#111827]/80 p-5">
            <div className="flex items-center justify-between"><div><h2 className="font-semibold">Implementation status</h2><p className="mt-1 text-xs text-slate-500">Current repository capabilities</p></div><CircleHelp size={18} className="text-slate-500" /></div>
            <div className="mt-6 space-y-4">
              {readiness.map(([name, status]) => <div key={name} className="flex items-center justify-between gap-3 border-b border-white/5 pb-3 last:border-0"><span className="text-sm text-slate-300">{name}</span><span className={`rounded-full px-2.5 py-1 text-[10px] ${status === "Implemented" ? "bg-emerald-400/10 text-emerald-300" : status === "Credential required" ? "bg-amber-400/10 text-amber-200" : "bg-slate-700/50 text-slate-400"}`}>{status}</span></div>)}
            </div>
          </article>
          <article className="rounded-2xl border border-white/10 bg-[#111827]/80 p-5">
            <h2 className="font-semibold">System configuration</h2><p className="mt-1 text-xs text-slate-500">Approved project defaults</p>
            <dl className="mt-6 space-y-4 text-sm">
              { [["Broker","Zerodha only"],["Market scope","NSE cash equity"],["Pine support","Documented subset"],["Backtesting","Historical / sample candles"],["Execution","Paper-only research"],["Timezone","Asia/Kolkata"]].map(([key,value]) => <div key={key} className="flex justify-between gap-3"><dt className="text-slate-500">{key}</dt><dd className="text-right text-slate-200">{value}</dd></div>)}
            </dl>
            <div className="mt-6 rounded-xl border border-blue-400/15 bg-blue-400/5 p-3 text-xs leading-5 text-blue-100/80">Connect Zerodha from the connection page after configuring backend credentials. CI cannot verify a real broker session.</div>
          </article>
        </div>
        <footer className="mt-8 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600"><span>PineScript Strategy Lab · Local-first development</span><span>Research and paper simulation only</span></footer>
      </section>
    </main>
  );
}
