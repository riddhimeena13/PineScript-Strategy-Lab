"use client";

import { useState } from "react";
import Link from "next/link";
import { globalSettingsApi, type GlobalSettings } from "@/lib/api";

type NumericSettingKey =
  | "default_quantity"
  | "default_stop_loss_pct"
  | "default_take_profit_pct"
  | "max_open_positions"
  | "max_daily_trades"
  | "max_daily_loss"
  | "daily_profit_target"
  | "account_capital"
  | "risk_per_trade_pct"
  | "max_capital_allocation";

const defaults: GlobalSettings = {
  trading_mode: "PAPER",
  trading_enabled: true,
  live_trading_enabled: false,
  default_quantity: 1,
  default_stop_loss_pct: 1,
  default_take_profit_pct: 2,
  max_open_positions: 3,
  max_daily_trades: 10,
  max_daily_loss: 5000,
  daily_profit_target: 10000,
  account_capital: 100000,
  risk_per_trade_pct: 1,
  max_capital_allocation: 100000,
  market_hours_only: true,
  market_open: "09:15:00",
  market_close: "15:30:00",
  timezone: "Asia/Kolkata",
};

export default function GlobalSettingsPage() {
  const [token, setToken] = useState("");
  const [unlocked, setUnlocked] = useState(false);
  const [settings, setSettings] = useState<GlobalSettings>(defaults);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [numericDrafts, setNumericDrafts] = useState<
    Partial<Record<NumericSettingKey, string>>
  >({});

  async function unlock() {
    setBusy(true);
    setError("");
    try {
      const data = await globalSettingsApi.get(token);
      setSettings(data);
      setNumericDrafts({});
      setUnlocked(true);
      setNotice("Global settings loaded from PostgreSQL.");
    } catch (err) {
      setUnlocked(false);
      setError(err instanceof Error ? err.message : "Authorization failed.");
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    setError("");
    setNotice("");

    const numericFields: Array<{ key: NumericSettingKey; label: string }> = [
      { key: "default_quantity", label: "Default Quantity" },
      { key: "default_stop_loss_pct", label: "Default Stop Loss (%)" },
      { key: "default_take_profit_pct", label: "Default Take Profit (%)" },
      { key: "max_open_positions", label: "Maximum Open Positions" },
      { key: "max_daily_trades", label: "Maximum Daily Trades" },
      { key: "max_daily_loss", label: "Maximum Daily Loss" },
      { key: "daily_profit_target", label: "Daily Profit Target" },
      { key: "account_capital", label: "Account Capital" },
      { key: "risk_per_trade_pct", label: "Risk Per Trade (%)" },
      { key: "max_capital_allocation", label: "Maximum Capital Allocation" },
    ];

    const integerKeys: NumericSettingKey[] = [
      "max_open_positions",
      "max_daily_trades",
    ];

    const validatedSettings: GlobalSettings = { ...settings };

    for (const field of numericFields) {
      const raw = numericDrafts[field.key] ?? String(settings[field.key]);

      if (raw.trim() === "") {
        setError(`${field.label}: value cannot be empty.`);
        return;
      }

      const value = Number(raw);

      if (!Number.isFinite(value) || value <= 0) {
        setError(`${field.label}: enter a valid number greater than zero.`);
        return;
      }

      if (integerKeys.includes(field.key) && !Number.isInteger(value)) {
        setError(`${field.label}: enter a whole number.`);
        return;
      }

      const percentageLimit =
        field.key === "default_stop_loss_pct" ? 50 :
        field.key === "risk_per_trade_pct" ? 10 :
        field.key === "default_take_profit_pct" ? 100 : null;
      if (percentageLimit !== null && value > percentageLimit) {
        setError(`${field.label}: percentage cannot exceed ${percentageLimit}.`);
        return;
      }

      (validatedSettings as unknown as Record<NumericSettingKey, number>)[field.key] =
        value;
    }

    setBusy(true);
    try {
      const data = await globalSettingsApi.update(token, {
        ...validatedSettings,
        trading_mode: "PAPER",
        live_trading_enabled: false,
        timezone: "Asia/Kolkata",
      });
      setSettings(data);
      setNumericDrafts({});
      setNotice("Settings saved successfully in PostgreSQL.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save settings.");
    } finally {
      setBusy(false);
    }
  }

  function update<K extends keyof GlobalSettings>(
    key: K,
    value: GlobalSettings[K],
  ) {
    setSettings((current) => ({ ...current, [key]: value }));
  }

  function numberField(
    key: NumericSettingKey,
    label: string,
    step = "1",
  ) {
    const draft = numericDrafts[key];
    const invalid =
      draft !== undefined &&
      (draft.trim() === "" ||
        !Number.isFinite(Number(draft)) ||
        Number(draft) <= 0 ||
        ((key === "max_open_positions" || key === "max_daily_trades") &&
          !Number.isInteger(Number(draft))) ||
        (key === "default_stop_loss_pct" && Number(draft) > 50) ||
        (key === "default_take_profit_pct" && Number(draft) > 100) ||
        (key === "risk_per_trade_pct" && Number(draft) > 10));

    return (
      <label className="block">
        <span className="mb-2 block text-sm text-slate-300">{label}</span>
        <input
          type="number"
          min="0"
          step={step}
          value={draft ?? String(settings[key])}
          aria-invalid={invalid}
          aria-describedby={invalid ? `${key}-error` : undefined}
          onChange={(event) => {
            setNumericDrafts((current) => ({
              ...current,
              [key]: event.target.value,
            }));
          }}
          className={`w-full rounded-lg border bg-[#0b1020] px-3 py-2.5 text-sm text-white outline-none focus:border-blue-400 ${invalid ? "border-red-400" : "border-white/10"}`}
        />
        {invalid && (
          <span id={`${key}-error`} className="mt-1 block text-xs text-red-300">
            Enter a valid value greater than zero
            {key === "max_open_positions" || key === "max_daily_trades"
              ? " (whole number)."
              : "."}
          </span>
        )}
      </label>
    );
  }

  function toggle(
    key: "trading_enabled" | "market_hours_only",
    label: string,
    description: string,
  ) {
    return (
      <div className="flex items-center justify-between gap-4 rounded-xl border border-white/10 bg-[#0b1020] p-4">
        <div>
          <p className="text-sm font-medium">{label}</p>
          <p className="mt-1 text-xs text-slate-500">{description}</p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={settings[key]}
          onClick={() => update(key, !settings[key])}
          className={`relative h-6 w-11 shrink-0 rounded-full transition ${settings[key] ? "bg-emerald-500" : "bg-slate-600"}`}
        >
          <span className={`absolute top-1 h-4 w-4 rounded-full bg-white transition ${settings[key] ? "left-6" : "left-1"}`} />
        </button>
      </div>
    );
  }

  return (
    <main className="min-h-screen bg-[#0b1020] px-5 py-8 text-slate-100 md:px-10">
      <div className="mx-auto max-w-5xl">
        <Link href="/" className="text-sm text-blue-300 hover:text-blue-200">
          ← Back to Dashboard
        </Link>

        <header className="mb-8 mt-6">
          <p className="text-xs tracking-widest text-slate-500">SYSTEM CONFIGURATION</p>
          <h1 className="mt-2 text-3xl font-semibold">Global Settings</h1>
          <p className="mt-2 text-sm text-slate-400">
            Centralized trading configuration and risk parameters.
          </p>
        </header>

        <section className="mb-6 rounded-2xl border border-white/10 bg-[#111827] p-6">
          <h2 className="font-semibold">Dashboard authorization</h2>
          <p className="mt-2 text-sm text-slate-400">
            Enter your backend Zerodha Dashboard Token. It remains in page memory only.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <input
              type="password"
              value={token}
              onChange={(event) => setToken(event.target.value)}
              placeholder="Dashboard access token"
              autoComplete="off"
              className="min-w-0 flex-1 rounded-lg border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm outline-none focus:border-blue-400"
            />
            <button
              onClick={() => void unlock()}
              disabled={busy || !token}
              className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium hover:bg-blue-500 disabled:opacity-50"
            >
              {busy ? "Please wait..." : unlocked ? "Reload Settings" : "Unlock"}
            </button>
          </div>
        </section>

        {unlocked && (
          <>
            <section className="mb-6 rounded-2xl border border-emerald-400/20 bg-[#111827] p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="font-semibold">Trading Safety</h2>
                  <p className="mt-1 text-xs text-slate-400">Broker order execution is disabled.</p>
                </div>
                <span className="rounded-full bg-emerald-400/10 px-3 py-1 text-xs text-emerald-300">
                  PAPER ONLY
                </span>
              </div>
              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <div className="rounded-xl border border-white/10 bg-[#0b1020] p-4">
                  <p className="text-sm text-slate-400">Trading Mode</p>
                  <p className="mt-2 font-semibold">PAPER</p>
                </div>
                <div className="rounded-xl border border-red-400/20 bg-red-400/5 p-4">
                  <p className="text-sm text-red-200">Live Trading</p>
                  <p className="mt-2 font-semibold text-red-300">LOCKED · DISABLED</p>
                </div>
              </div>
              <div className="mt-4">
                {toggle("trading_enabled", "Paper Trading Enabled", "Allow new virtual paper positions.")}
              </div>
            </section>

            <section className="mb-6 rounded-2xl border border-white/10 bg-[#111827] p-6">
              <h2 className="font-semibold">Default Trade Parameters</h2>
              <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {numberField("default_quantity", "Default Quantity", "0.01")}
                {numberField("default_stop_loss_pct", "Default Stop Loss (%)", "0.1")}
                {numberField("default_take_profit_pct", "Default Take Profit (%)", "0.1")}
              </div>
            </section>

            <section className="mb-6 rounded-2xl border border-white/10 bg-[#111827] p-6">
              <h2 className="font-semibold">Risk Management</h2>
              <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {numberField("max_open_positions", "Maximum Open Positions")}
                {numberField("max_daily_trades", "Maximum Daily Trades")}
                {numberField("max_daily_loss", "Maximum Daily Loss (₹)", "100")}
                {numberField("daily_profit_target", "Daily Profit Target (₹)", "100")}
                {numberField("account_capital", "Account Capital (₹)", "1000")}
                {numberField("risk_per_trade_pct", "Risk Per Trade (%)", "0.1")}
                {numberField("max_capital_allocation", "Maximum Capital Allocation (₹)", "1000")}
              </div>
            </section>

            <section className="mb-6 rounded-2xl border border-white/10 bg-[#111827] p-6">
              <h2 className="font-semibold">Market Hours</h2>
              <div className="mt-5">
                {toggle("market_hours_only", "Trade During Market Hours Only", "Restrict new paper positions to configured market hours.")}
              </div>
              <div className="mt-5 grid gap-5 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-2 block text-sm text-slate-300">Market Open</span>
                  <input
                    type="time"
                    value={settings.market_open.slice(0, 5)}
                    onChange={(event) => update("market_open", event.target.value + ":00")}
                    className="w-full rounded-lg border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm"
                  />
                </label>
                <label className="block">
                  <span className="mb-2 block text-sm text-slate-300">Market Close</span>
                  <input
                    type="time"
                    value={settings.market_close.slice(0, 5)}
                    onChange={(event) => update("market_close", event.target.value + ":00")}
                    className="w-full rounded-lg border border-white/10 bg-[#0b1020] px-3 py-2.5 text-sm"
                  />
                </label>
              </div>
              <p className="mt-4 text-sm text-slate-400">Timezone: Asia/Kolkata (IST)</p>
            </section>

            <div className="sticky bottom-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-[#111827]/95 p-4 shadow-xl backdrop-blur">
              <p className="text-xs text-slate-400">Changes are saved to PostgreSQL.</p>
              <button
                onClick={() => void save()}
                disabled={busy}
                className="rounded-lg bg-emerald-600 px-6 py-3 text-sm font-semibold hover:bg-emerald-500 disabled:opacity-50"
              >
                {busy ? "Saving..." : "Save Global Settings"}
              </button>
            </div>
          </>
        )}

        {notice && <p role="status" className="mt-5 rounded-lg border border-emerald-400/20 bg-emerald-400/5 p-3 text-sm text-emerald-200">{notice}</p>}
        {error && <p role="alert" className="mt-5 rounded-lg border border-red-400/20 bg-red-400/5 p-3 text-sm text-red-200">{error}</p>}
      </div>
    </main>
  );
}

