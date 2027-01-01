"use client";

import Editor, { type BeforeMount } from "@monaco-editor/react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Check, CircleAlert, Clock3, Save, ShieldCheck, Play } from "lucide-react";
import { CompileResult, compilerApi, StrategyDetail, strategyApi } from "@/lib/api";

const configurePineLanguage: BeforeMount = (monaco) => {
  monaco.languages.register({ id: "pine" });
  monaco.languages.setMonarchTokensProvider("pine", {
    tokenizer: {
      root: [
        [/\/\/.*$/, "comment"],
        [/\b(strategy|indicator|if|else|for|to|by|var|true|false)\b/, "keyword"],
        [/\b(ta|math|input|strategy)\.[a-zA-Z_][\w]*/, "type"],
        [/\b(open|high|low|close|volume|time|bar_index)\b/, "variable.predefined"],
        [/\b\d+(\.\d+)?\b/, "number"],
        [/"([^"\\\\]|\\\\.)*"/, "string"],
        [/[a-zA-Z_][\w]*/, "identifier"],
      ],
    },
  });
};

export default function PineEditorPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [strategy, setStrategy] = useState<StrategyDetail | null>(null);
  const [versions, setVersions] = useState<import("@/lib/api").StrategyVersion[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [source, setSource] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [validating, setValidating] = useState(false);
  const [compileResult, setCompileResult] = useState<CompileResult | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [result, history] = await Promise.all([strategyApi.get(id), strategyApi.versions(id)]);
      setStrategy(result);
      setVersions(history);
      setName(result.name);
      setDescription(result.description ?? "");
      setSource(result.latest_version?.pine_source ?? "");
      setError("");
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load strategy"); }
    finally { setLoading(false); }
  }, [id]);

  useEffect(() => { void load(); }, [load]);

  async function validate() {
    setValidating(true); setError(""); setCompileResult(null);
    try { setCompileResult(await compilerApi.validate(source)); }
    catch (e) { setError(e instanceof Error ? e.message : "Validation request failed"); }
    finally { setValidating(false); }
  }

  async function save() {
    if (!strategy || !source.trim()) { setError("Pine Script source cannot be empty."); return; }
    setSaving(true); setError(""); setMessage("");
    try {
      await strategyApi.update(id, { name, description: description || null });
      const version = await strategyApi.saveVersion(id, source);
      const refreshed = await strategyApi.get(id);
      setStrategy(refreshed);
      setVersions(await strategyApi.versions(id));
      setMessage(`Saved as version ${version.version_number} · ${version.source_hash.slice(0, 12)}`);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to save strategy"); }
    finally { setSaving(false); }
  }

  if (loading) return <main className="min-h-screen bg-[#090d16] p-8 text-slate-300">Loading Pine Editor...</main>;
  if (!strategy) return <main className="min-h-screen bg-[#090d16] p-8 text-rose-200">{error || "Strategy not found"}</main>;

  return (
    <main className="flex min-h-screen flex-col bg-[#090d16] text-slate-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0c1220] px-4 py-3">
        <div className="flex min-w-0 items-center gap-3"><Link href="/strategies" className="rounded-lg p-2 text-slate-400 hover:bg-white/5 hover:text-white"><ArrowLeft size={17}/></Link><div className="min-w-0"><input value={name} onChange={e=>setName(e.target.value)} aria-label="Strategy name" className="w-full max-w-sm border-0 bg-transparent text-sm font-semibold outline-none focus:text-blue-200"/><p className="text-[10px] text-slate-500">Pine Script · Version {strategy.latest_version?.version_number ?? 0}</p></div></div>
        <div className="flex items-center gap-2"><span className="hidden items-center gap-1.5 text-[11px] text-emerald-300 sm:flex"><ShieldCheck size={13}/> Paper-only workspace</span><button onClick={validate} disabled={validating || !source.trim()} className="inline-flex items-center gap-2 rounded-lg border border-cyan-400/30 px-3 py-2 text-sm text-cyan-200 hover:bg-cyan-400/10 disabled:opacity-50"><Play size={14}/>{validating ? "Checking..." : "Validate"}</button><button onClick={save} disabled={saving} className="inline-flex items-center gap-2 rounded-lg bg-blue-500 px-4 py-2 text-sm font-medium hover:bg-blue-400 disabled:opacity-50"><Save size={15}/>{saving ? "Saving..." : "Save Version"}</button></div>
      </header>
      <div className="flex flex-wrap items-center gap-3 border-b border-white/10 px-5 py-2 text-xs text-slate-500"><span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-amber-400"/> Draft editor</span><span>•</span><span>Static Pine v6 validation available</span><span>•</span><span>Saving creates an immutable version</span></div>
      {error && <div role="alert" className="mx-4 mt-3 flex items-center gap-2 rounded-lg border border-rose-400/20 bg-rose-400/10 p-3 text-sm text-rose-200"><CircleAlert size={16}/>{error}</div>}
      {message && <div role="status" className="mx-4 mt-3 flex items-center gap-2 rounded-lg border border-emerald-400/20 bg-emerald-400/10 p-3 text-sm text-emerald-200"><Check size={16}/>{message}</div>}
      {compileResult && <div className={`mx-4 mt-3 rounded-lg border p-3 text-xs ${compileResult.valid ? "border-emerald-400/20 bg-emerald-400/5 text-emerald-200" : "border-rose-400/20 bg-rose-400/5 text-rose-200"}`}><div className="mb-2 font-semibold">{compileResult.valid ? "Static validation passed" : "Validation issues found"} · {compileResult.script_type ?? "Unknown script"} · Pine {compileResult.language_version ?? "version missing"}</div>{compileResult.diagnostics.length === 0 ? <p className="text-slate-400">No static issues detected. This is not full Pine compilation.</p> : compileResult.diagnostics.map((item,index) => <p key={`${item.code}-${index}`} className="mt-1">{item.code} · Line {item.line}:{item.column} · {item.message}</p>)}</div>}
      <section className="grid min-h-[calc(100vh-120px)] flex-1 grid-cols-1 xl:grid-cols-[minmax(0,1fr)_280px]">
        <div className="min-h-[560px] border-b border-white/10 xl:border-b-0 xl:border-r"><Editor height="100%" defaultLanguage="pine" language="pine" beforeMount={configurePineLanguage} theme="vs-dark" value={source} onChange={value=>setSource(value ?? "")} options={{ minimap:{enabled:false}, fontSize:14, lineNumbers:"on", wordWrap:"on", automaticLayout:true, tabSize:4, scrollBeyondLastLine:false, padding:{top:16}, smoothScrolling:true }} /></div>
        <aside className="space-y-5 bg-[#0c1220] p-5"><div><h2 className="text-sm font-semibold">Strategy properties</h2><p className="mt-1 text-xs text-slate-500">Metadata is saved with the strategy.</p></div><label className="block"><span className="mb-2 block text-xs text-slate-400">Strategy name</span><input value={name} onChange={e=>setName(e.target.value)} className="w-full rounded-lg border border-white/10 bg-[#111827] px-3 py-2 text-sm outline-none focus:border-blue-400/50"/></label><label className="block"><span className="mb-2 block text-xs text-slate-400">Description</span><textarea value={description} onChange={e=>setDescription(e.target.value)} rows={4} className="w-full resize-y rounded-lg border border-white/10 bg-[#111827] px-3 py-2 text-sm outline-none focus:border-blue-400/50"/></label><div className="rounded-xl border border-white/10 bg-[#111827] p-3"><div className="flex items-center gap-2 text-xs font-medium text-slate-300"><Clock3 size={14}/> Version history</div><p className="mt-2 text-xs leading-5 text-slate-500">Current version: {strategy.latest_version?.version_number ?? "—"}</p><p className="mt-1 break-all text-[10px] text-slate-600">{strategy.latest_version?.source_hash ?? "No source hash"}</p><p className="mt-3 text-[11px] text-slate-500">Previous saved versions remain immutable. Saving source creates a new version.</p><div className="mt-3 max-h-52 space-y-2 overflow-y-auto">{versions.map(v => <div key={v.id} className="flex items-center justify-between gap-2 rounded-lg bg-[#0c1220] px-2.5 py-2"><div><p className="text-xs text-slate-300">Version {v.version_number}</p><p className="text-[10px] text-slate-600">{new Date(v.created_at).toLocaleString()}</p></div><button onClick={() => { setSource(v.pine_source); setMessage(`Loaded version ${v.version_number} into editor. Save to create a new version.`); }} className="text-[10px] text-blue-300 hover:text-blue-200">Load</button></div>)}</div></div><div className="rounded-xl border border-amber-400/15 bg-amber-400/5 p-3 text-xs leading-5 text-amber-100/70">Compile, Backtest and Paper Test will become available after the Pine Script runtime and execution engines are implemented.</div><button onClick={save} disabled={saving} className="flex w-full items-center justify-center gap-2 rounded-lg border border-blue-400/30 bg-blue-400/10 px-3 py-2.5 text-sm text-blue-200 hover:bg-blue-400/15 disabled:opacity-50"><Save size={15}/> Save new version</button></aside>
      </section>
    </main>
  );
}
