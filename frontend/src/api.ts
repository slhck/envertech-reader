export type ModuleLatest = {
  module_serial: string;
  power_w: number;
  energy_kwh: number;
  dc_v: number;
  ac_v: number;
  freq_hz: number;
  timestamp: number;
};

export type CurrentResponse = {
  timestamp: number;
  modules: ModuleLatest[];
};

export type TodayModule = {
  serial: string;
  energy_today_kwh: number;
  samples: { t: number; p: number }[];
};

export type TodayResponse = {
  since: number;
  until: number;
  modules: TodayModule[];
};

export type RangeResponse = {
  days: number;
  modules: string[];
  daily: { day: number; modules: Record<string, number> }[];
};

export type Health = {
  status: string;
  host: string;
  port: number;
  max_cache_hours: number;
  last_frame_ts: number | null;
  last_frame_age_s: number | null;
  frames_seen: number;
};

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path} → HTTP ${r.status}`);
  return (await r.json()) as T;
}

export const api = {
  current: () => get<CurrentResponse>("/api/current"),
  today: () => get<TodayResponse>("/api/today"),
  range: (days: number) => get<RangeResponse>(`/api/range?days=${days}`),
  health: () => get<Health>("/api/health"),
};
