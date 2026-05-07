import { ReactNode, useEffect, useState } from "react";
import { api, CurrentResponse, Health, RangeResponse, TodayResponse } from "./api";
import { CurrentPower } from "./components/CurrentPower";
import { DayChart } from "./components/DayChart";
import { WeekChart } from "./components/WeekChart";

type Mode = "day" | "week";

export default function App() {
  const [mode, setMode] = useState<Mode>("day");
  const [days, setDays] = useState(7);
  const [current, setCurrent] = useState<CurrentResponse | null>(null);
  const [today, setToday] = useState<TodayResponse | null>(null);
  const [range, setRange] = useState<RangeResponse | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const refresh = async () => {
      try {
        const [c, t, h] = await Promise.all([api.current(), api.today(), api.health()]);
        if (cancelled) return;
        setCurrent(c);
        setToday(t);
        setHealth(h);
        setError(null);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      }
    };
    refresh();
    const id = setInterval(refresh, 30_000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  useEffect(() => {
    if (mode !== "week") return;
    let cancelled = false;
    api
      .range(days)
      .then((r) => !cancelled && setRange(r))
      .catch((e) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      cancelled = true;
    };
  }, [mode, days]);

  const totalPowerNow = current?.modules.reduce((acc, m) => acc + m.power_w, 0) ?? 0;
  const totalEnergyToday = today?.modules.reduce((acc, m) => acc + m.energy_today_kwh, 0) ?? 0;

  return (
    <div className="min-h-full">
      <header className="border-b border-border">
        <div className="max-w-6xl mx-auto px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight">Envertech Solar</h1>
            <p className="text-xs text-muted">
              {health?.last_frame_age_s != null
                ? `last frame ${formatAge(health.last_frame_age_s)} ago`
                : "waiting for data…"}
              {health?.host && <span> · {health.host}:{health.port}</span>}
            </p>
          </div>
          <div className="flex items-baseline gap-6">
            <Headline label="now" value={`${totalPowerNow.toFixed(1)} W`} />
            <Headline label="today" value={`${totalEnergyToday.toFixed(2)} kWh`} />
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-6 space-y-6">
        {error && (
          <div className="bg-red-900/30 border border-red-700/40 text-red-200 px-4 py-2 rounded-md text-sm">
            {error}
          </div>
        )}

        <CurrentPower data={current} />

        <section className="bg-panel border border-border rounded-lg p-4">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-sm font-medium uppercase tracking-wider text-muted">
              {mode === "day" ? "Today's Power" : `Last ${days} Days`}
            </h2>
            <div className="flex items-center gap-2">
              {mode === "week" && (
                <select
                  value={days}
                  onChange={(e) => setDays(Number(e.target.value))}
                  className="bg-bg border border-border rounded px-2 py-1 text-sm focus:outline-none focus:border-accent"
                >
                  {[3, 7, 14, 30].map((n) => (
                    <option key={n} value={n}>
                      {n} days
                    </option>
                  ))}
                </select>
              )}
              <div className="inline-flex rounded-md border border-border overflow-hidden">
                <ModeButton active={mode === "day"} onClick={() => setMode("day")}>Day</ModeButton>
                <ModeButton active={mode === "week"} onClick={() => setMode("week")}>Week</ModeButton>
              </div>
            </div>
          </div>

          {mode === "day" ? <DayChart data={today} /> : <WeekChart data={range} />}
        </section>
      </main>
    </div>
  );
}

function Headline({ label, value }: { label: string; value: string }) {
  return (
    <div className="text-right">
      <div className="text-xs uppercase text-muted tracking-wider">{label}</div>
      <div className="text-2xl font-mono tabular-nums">{value}</div>
    </div>
  );
}

function ModeButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`px-3 py-1 text-sm transition ${
        active ? "bg-accent text-black" : "bg-panel text-zinc-200 hover:bg-bg"
      }`}
    >
      {children}
    </button>
  );
}

function formatAge(s: number): string {
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.round(s / 60)}m`;
  return `${Math.round(s / 3600)}h`;
}
