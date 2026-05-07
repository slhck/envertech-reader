import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { RangeResponse } from "../api";

const COLORS = ["#f0b429", "#3b82f6", "#10b981", "#ef4444", "#a855f7"];

export function WeekChart({ data }: { data: RangeResponse | null }) {
  if (!data) {
    return (
      <div className="text-muted text-sm h-72 flex items-center justify-center">
        Loading…
      </div>
    );
  }
  if (data.modules.length === 0) {
    return (
      <div className="text-muted text-sm h-72 flex items-center justify-center">
        No data in this range yet.
      </div>
    );
  }

  const rows = data.daily.map((d) => {
    const row: Record<string, number | string> = {
      day: new Date(d.day * 1000).toLocaleDateString([], {
        month: "short",
        day: "numeric",
      }),
    };
    for (const s of data.modules) row[s] = d.modules[s] ?? 0;
    return row;
  });

  return (
    <div className="h-72">
      <ResponsiveContainer>
        <BarChart data={rows} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="#262a30" strokeDasharray="3 3" />
          <XAxis dataKey="day" stroke="#8b929b" fontSize={11} />
          <YAxis stroke="#8b929b" fontSize={11} unit=" kWh" width={56} />
          <Tooltip
            contentStyle={{
              background: "#15181d",
              border: "1px solid #262a30",
              borderRadius: 6,
              fontSize: 12,
            }}
            formatter={(v: number, name) => [`${v.toFixed(2)} kWh`, name]}
            cursor={{ fill: "rgba(255,255,255,0.04)" }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          {data.modules.map((s, i) => (
            <Bar
              key={s}
              dataKey={s}
              name={`Module ${i + 1}`}
              fill={COLORS[i % COLORS.length]}
              radius={[2, 2, 0, 0]}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
