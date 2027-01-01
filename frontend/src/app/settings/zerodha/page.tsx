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
  const [dashboardToken, setDashboardToken] = useState("");
  const [unlocked, setUnlocked] = useState(false);
  const [status, setStatus] = useState<Status | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const headers = { Authorization: "Bearer " + dashboardToken, "Content-Type": "application/json" };

  const loadStatus = useCallback(async () => {
    if (!unlocked) return;
    try {
      const response = await fetch(API + "/api/zerodha/status", { headers, cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Unable to check Zerodha status.");
      setStatus(data);
      setNotice(data.message);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to check Zerodha status.");
      setUnlocked(false);
    }
  }, [dashboardToken, unlocked]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("connected") === "1") setNotice("Zerodha login callback received. Unlock the panel to verify session.");
  }, []);

  async function unlock() {
    setBusy(true);
    try {
      const response = await fetch(API + "/api/zerodha/status", {
        headers: { Authorization: "Bearer " + dashboardToken },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Dashboard token is invalid.");
      setStatus(data);
      setUnlocked(true);
      setNotice(data.message);
    } catch (error) {
      setUnlocked(false);
      setNotice(error instanceof Error ? error.message : "Unable to unlock dashboard controls.");
    } finally {
      setBusy(false);
    }
  }

  async function connect() {
    setBusy(true);
    try {
      const response = await fetch(API + "/api/zerodha/login", {
        method: "POST",
        headers: { Authorization: "Bearer " + dashboardToken },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Unable to start Zerodha login.");
      window.location.assign(data.login_url);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to start Zerodha login.");
      setBusy(false);
    }
  }

  async function refresh() {
    setBusy(true);
    try {
      const response = await fetch(API + "/api/zerodha/refresh", { method: "POST", headers });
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
      const response = await fetch(API + "/api/zerodha/session", { method: "DELETE", headers });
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
          <h2 className="font-semibold">Dashboard authorization</h2>
          <p className="mt-2 text-sm text-slate-400">Enter the backend ZERODHA_DASHBOARD_TOKEN. It stays in this page's memory and is not saved in browser storage.</p>
          <div className="mt-4 flex flex-wrap gap-3">
            <input
              type="password"
              value={dashboardToken}
              onChange={(event) => setDashboardToken(event.target.value)}
              placeholder="Dashboard access token"
              autoComplete="off"
              className="min-w-0 flex-1 rounded-lg border border-white/15 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
            />
            <button onClick={() => void unlock()} disabled={busy || !dashboardToken} className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium hover:bg-blue-500 disabled:opacity-50">Unlock</button>
          </div>
        </section>

        {unlocked && <section className="mt-5 rounded-2xl border border-white/10 bg-[#111827] p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-semibold">Kite Connect session</h2>
            <span className={status?.connected ? "rounded-full bg-emerald-400/10 px-3 py-1 text-xs text-emerald-300" : "rounded-full bg-amber-400/10 px-3 py-1 text-xs text-amber-200"}>
              {status?.connected ? "Connected" : status?.configured ? "Disconnected" : "Not configured"}
            </span>
          </div>
          <p className="mt-4 text-sm text-slate-300">{status?.message ?? "Checking connection…"}</p>
          {status?.user_id && <p className="mt-2 text-xs text-slate-500">Kite user ID: {status.user_id}</p>}
          {status?.login_time && <p className="mt-1 text-xs text-slate-500">Login time: {status.login_time}</p>}
          <div className="mt-6 flex flex-wrap gap-3">
            <button onClick={() => void connect()} disabled={busy} className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium hover:bg-blue-500 disabled:opacity-50">Connect with Zerodha</button>
            <button onClick={() => void loadStatus()} disabled={busy} className="rounded-lg border border-white/15 px-4 py-2.5 text-sm hover:bg-white/5 disabled:opacity-50">Check status</button>
            {status?.refresh_supported && <button onClick={() => void refresh()} disabled={busy} className="rounded-lg border border-emerald-400/30 px-4 py-2.5 text-sm text-emerald-200 hover:bg-emerald-400/10 disabled:opacity-50">{busy ? "Working…" : "Refresh session"}</button>}
            {status?.connected && <button onClick={() => void disconnect()} disabled={busy} className="rounded-lg border border-red-400/30 px-4 py-2.5 text-sm text-red-200 hover:bg-red-400/10 disabled:opacity-50">Disconnect</button>}
          </div>
        </section>}

        <section className="mt-5 rounded-2xl border border-white/10 bg-[#111827]/70 p-6 text-sm leading-6 text-slate-400">
          <h2 className="mb-2 font-semibold text-slate-200">Daily login and token policy</h2>
          Kite access tokens normally expire the following morning. Zerodha only issues refresh tokens to certain approved platforms. If your app is eligible, the backend attempts renewal automatically after day rollover. Otherwise, use Connect with Zerodha once each trading day. API credentials and encrypted session tokens remain backend-side.
        </section>
        {notice && <p role="status" className="mt-5 rounded-lg border border-blue-400/20 bg-blue-400/5 p-3 text-sm text-blue-100">{notice}</p>}
      </div>
    </main>
  );
}
