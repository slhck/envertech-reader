import { CurrentResponse } from "../api";

export function CurrentPower({ data }: { data: CurrentResponse | null }) {
  if (!data) {
    return <div className="text-muted text-sm">Loading current data…</div>;
  }
  if (data.modules.length === 0) {
    return (
      <div className="bg-panel border border-border rounded-lg p-4 text-muted text-sm">
        No data yet — waiting for the first frame from the datalogger.
      </div>
    );
  }

  return (
    <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {data.modules.map((m, i) => (
        <div
          key={m.module_serial}
          className="bg-panel border border-border rounded-lg p-4"
        >
          <div className="flex items-baseline justify-between mb-3">
            <div>
              <div className="text-xs uppercase tracking-wider text-muted">
                module {i + 1}
              </div>
              <div className="font-mono text-sm">{m.module_serial}</div>
            </div>
            <div className="text-right">
              <div className="text-3xl font-mono tabular-nums">
                {m.power_w.toFixed(1)}
                <span className="text-base text-muted ml-1">W</span>
              </div>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3 text-xs">
            <Stat label="DC" value={`${m.dc_v.toFixed(1)} V`} />
            <Stat label="AC" value={`${m.ac_v.toFixed(1)} V`} />
            <Stat label="Freq" value={`${m.freq_hz.toFixed(2)} Hz`} />
          </div>
          <div className="mt-3 text-xs text-muted">
            Lifetime:{" "}
            <span className="font-mono text-zinc-300">
              {m.energy_kwh.toFixed(2)} kWh
            </span>
          </div>
        </div>
      ))}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="uppercase text-muted tracking-wider">{label}</div>
      <div className="font-mono">{value}</div>
    </div>
  );
}
