import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { TodayResponse } from "../api";

const COLORS = ["#f0b429", "#3b82f6", "#10b981", "#ef4444", "#a855f7"];

export function DayChart({ data }: { data: TodayResponse | null }) {
  if (!data || data.modules.length === 0) {
    return (
      <div className="text-muted text-sm h-72 flex items-center justify-center">
        No data for today yet.
      </div>
    );
  }

  // Merge per-module sample series into rows keyed by timestamp.
  const tsSet = new Set<number>();
  data.modules.forEach((m) => m.samples.forEach((s) => tsSet.add(s.t)));
  const tsList = Array.from(tsSet).sort((a, b) => a - b);
  const samplesBySerial = new Map(
    data.modules.map((m) => [m.serial, new Map(m.samples.map((s) => [s.t, s.p]))]),
  );
  const rows = tsList.map((t) => {
    const row: Record<string, number> = { t };
    for (const m of data.modules) {
      const v = samplesBySerial.get(m.serial)?.get(t);
      if (v !== undefined) row[m.serial] = v;
    }
    return row;
  });

  return (
    <div className="h-72">
      <ResponsiveContainer>
        <AreaChart data={rows} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
          <defs>
            {data.modules.map((m, i) => (
              <linearGradient
                key={m.serial}
                id={`grad-${m.serial}`}
                x1="0"
                y1="0"
                x2="0"
                y2="1"
              >
                <stop
                  offset="0%"
                  stopColor={COLORS[i % COLORS.length]}
                  stopOpacity={0.45}
                />
                <stop
                  offset="100%"
                  stopColor={COLORS[i % COLORS.length]}
                  stopOpacity={0}
                />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid stroke="#262a30" strokeDasharray="3 3" />
          <XAxis
            dataKey="t"
            type="number"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(t) =>
              new Date((t as number) * 1000).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })
            }
            stroke="#8b929b"
            fontSize={11}
          />
          <YAxis stroke="#8b929b" fontSize={11} unit=" W" width={56} />
          <Tooltip
            contentStyle={{
              background: "#15181d",
              border: "1px solid #262a30",
              borderRadius: 6,
              fontSize: 12,
            }}
            labelFormatter={(t) =>
              new Date((t as number) * 1000).toLocaleTimeString()
            }
            formatter={(v: number, name) => [`${v.toFixed(1)} W`, name]}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          {data.modules.map((m, i) => (
            <Area
              key={m.serial}
              type="monotone"
              dataKey={m.serial}
              name={`Module ${i + 1}`}
              stroke={COLORS[i % COLORS.length]}
              fill={`url(#grad-${m.serial})`}
              strokeWidth={2}
              isAnimationActive={false}
              connectNulls
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
