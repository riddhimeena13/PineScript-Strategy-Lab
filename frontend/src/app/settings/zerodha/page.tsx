"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Status = {
  configured: boolean;
  connected: boolean;
  refresh_supported: boolean;
  user_id?: string;
  login_time?: string;
  message: string;
};

export default function ZerodhaSettingsPage() {
  const [status, setStatus] = useState<Status | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const loadStatus = useCallback(async () => {
    try {
      const response = await fetch(`${API}/api/zerodha/status`, { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Unable to check Zerodha status.");
      setStatus(data);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to check Zerodha status.");
    }
  }, []);

  useEffect(() => {
    void loadStatus();
    const params = new URLSearchParams(window.location.search);
    if (params.get("connected") === "1") setNotice("Zerodha login completed. Checking session…");
  }, [loadStatus]);

  async function refresh() {
    setBusy(true);
    setNotice("");
    try {
      const response = await fetch(`${API}/api/zerodha/refresh`, { method: "POST" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Refresh failed.");
      setNotice(data.message);
      await loadStatus();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Refresh failed.");
    } finally {
      setBusy(false);
    }
  }

  async function disconnect() {
    setBusy(true);
    try {
      const response = await fetch(`${API}/api/zerodha/session`, { method: "DELETE" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Disconnect failed.");
      setNotice(data.message);
      await loadStatus();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Disconnect failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#0b1020] px-5 py-10 text-slate-100 md:px-10">
      <div className="mx-auto max-w-3xl">
        <Link href="/" className="text-sm text-blue-300 hover:text-blue-200">← Back to Dashboard</Link>
        <h1 className="mt-6 text-3xl font-semibold">Zerodha Connection</h1>
        <p className="mt-2 text-sm text-slate-400">Secure Kite Connect login for read-only market data and backtesting.</p>

        <section className="mt-8 rounded-2xl border border-white/10 bg-[#111827] p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-semibold">Kite Connect session</h2>
            <span className={`rounded-full px-3 py-1 text-xs ${status?.connected ? "bg-emerald-400/10 text-emerald-300" : "bg-amber-400/10 text-amber-200"}`}>
              {status?.connected ? "Connected" : status?.configured ? "Disconnected" : "Not configured"}
            </span>
          </div>
          <p className="mt-4 text-sm text-slate-300">{status?.message ?? "Checking connection…"}</p>
          {status?.user_id && <p className="mt-2 text-xs text-slate-500">Kite user ID: {status.user_id}</p>}
          {status?.login_time && <p className="mt-1 text-xs text-slate-500">Login time: {status.login_time}</p>}
          <div className="mt-6 flex flex-wrap gap-3">
            <a href={`${API}/api/zerodha/login`} className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium hover:bg-blue-500">Connect with Zerodha</a>
            <button onClick={() => void loadStatus()} disabled={busy} className="rounded-lg border border-white/15 px-4 py-2.5 text-sm hover:bg-white/5 disabled:opacity-50">Check status</button>
            {status?.refresh_supported && <button onClick={() => void refresh()} disabled={busy} className="rounded-lg border border-emerald-400/30 px-4 py-2.5 text-sm text-emerald-200 hover:bg-emerald-400/10 disabled:opacity-50">{busy ? "Working…" : "Refresh session"}</button>}
            {status?.connected && <button onClick={() => void disconnect()} disabled={busy} className="rounded-lg border border-red-400/30 px-4 py-2.5 text-sm text-red-200 hover:bg-red-400/10 disabled:opacity-50">Disconnect</button>}
          </div>
          {notice && <p role="status" className="mt-5 rounded-lg border border-blue-400/20 bg-blue-400/5 p-3 text-sm text-blue-100">{notice}</p>}
        </section>

        <section className="mt-5 rounded-2xl border border-white/10 bg-[#111827]/70 p-6 text-sm leading-6 text-slate-400">
          <h2 className="mb-2 font-semibold text-slate-200">Daily login and token policy</h2>
          Kite access tokens normally expire the following morning. Zerodha only issues refresh tokens to certain approved platforms. If your app is not eligible, use Connect with Zerodha once each trading day. The API secret and encrypted session tokens remain on the backend; never add them to frontend environment variables.
        </section>
      </div>
    </main>
  );
}
