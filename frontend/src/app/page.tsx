"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  Download,
  ExternalLink,
  Layers,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  X,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const ROBLOX_PREFILL_URL =
  "https://create.roblox.com/dashboard/credentials?prefill=1&scope=universe.analytics::read";

type MetricKey =
  | "DailyActiveUsers"
  | "AverageSessionLengthMinutes"
  | "ForwardD1Retention"
  | "DailyRevenue";

const METRIC_META: Record<MetricKey, { label: string; short: string }> = {
  DailyActiveUsers: { label: "Daily Active Users (DAU)", short: "DAU" },
  ForwardD1Retention: { label: "Day-1 Retention", short: "D1 Retention" },
  AverageSessionLengthMinutes: { label: "Avg Session Length", short: "Session" },
  DailyRevenue: { label: "Daily Revenue (Robux)", short: "Revenue" },
};

interface ImpactWindow {
  before_avg: number;
  after_avg: number;
  pct_change: number;
}

interface DashboardData {
  game_label: string;
  days_available: number;
  kpis: Record<string, { latest: number; avg_7d: number; peak: number }>;
  series: Record<string, { date: string; value: number }[]>;
  devices_series: Record<string, string | number>[];
  milestones: {
    date: string;
    label: string;
    category: string;
    metric_impact: Record<string, ImpactWindow | null>;
    device_impact: Record<string, ImpactWindow | null>;
  }[];
  findings: {
    severity: "alert" | "positive";
    metric: string;
    z_score: number;
    message: string;
  }[];
  weekly_report_md: string;
}

function formatMetric(val: number | undefined, key: string): string {
  if (val === undefined || val === null) return "—";
  if (key === "ForwardD1Retention") return `${(val * 100).toFixed(1)}%`;
  if (key === "AverageSessionLengthMinutes") return `${val.toFixed(1)} min`;
  return Math.round(val).toLocaleString();
}

export default function Home() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [isLive, setIsLive] = useState<boolean>(false);
  const [error, setError] = useState<string>("");
  const [activeTab, setActiveTab] = useState<"overview" | "impact" | "report">("overview");
  const [metric, setMetric] = useState<MetricKey>("DailyActiveUsers");
  const [sensitivity, setSensitivity] = useState<number>(2.0);
  const [milestoneIdx, setMilestoneIdx] = useState<number>(0);

  // Connect Game Modal state
  const [showConnect, setShowConnect] = useState<boolean>(false);
  const [universeId, setUniverseId] = useState<string>("");
  const [apiKey, setApiKey] = useState<string>("");
  const [daysBack, setDaysBack] = useState<number>(30);
  const [connectLoading, setConnectLoading] = useState<boolean>(false);
  const [connectError, setConnectError] = useState<string>("");

  // AI Action Plan state
  const [aiPlan, setAiPlan] = useState<string>("");
  const [aiLoading, setAiLoading] = useState<boolean>(false);
  const [aiError, setAiError] = useState<string>("");

  function loadDemo(zVal: number) {
    setError("");
    setIsLive(false);
    setAiPlan("");
    fetch(`${API_BASE}/api/demo?z_threshold=${zVal}`)
      .then((res) => {
        if (!res.ok) throw new Error(`Backend returned ${res.status}`);
        return res.json();
      })
      .then((json: DashboardData) => setData(json))
      .catch((err) =>
        setError(`Could not reach FastAPI backend (${err.message}). Make sure uvicorn is running on port 8000.`)
      );
  }

  useEffect(() => {
    if (!isLive) {
      loadDemo(sensitivity);
    }
  }, [sensitivity, isLive]);

  async function handleConnectLive(e: React.FormEvent) {
    e.preventDefault();
    setConnectError("");
    if (!universeId.trim() || !apiKey.trim()) {
      setConnectError("Please enter both your Universe ID and read-only API key.");
      return;
    }
    setConnectLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/live`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          universe_id: universeId.trim(),
          api_key: apiKey.trim(),
          days: daysBack,
          z_threshold: sensitivity,
        }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.detail || "Failed to fetch live game analytics");
      setData(json);
      setIsLive(true);
      setAiPlan("");
      setShowConnect(false);
    } catch (err) {
      setConnectError(err instanceof Error ? err.message : "Could not connect to Roblox API");
    } finally {
      setConnectLoading(false);
    }
  }

  async function handleGenerateAI() {
    if (!data) return;
    setAiLoading(true);
    setAiError("");
    try {
      const res = await fetch(`${API_BASE}/api/ai-plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ report_md: data.weekly_report_md }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.detail || "Failed to generate AI plan");
      setAiPlan(json.plan);
    } catch (err) {
      setAiError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setAiLoading(false);
    }
  }

  function handleDownloadReport() {
    if (!data) return;
    const blob = new Blob([data.weekly_report_md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "rolytics_weekly_report.md";
    a.click();
    URL.revokeObjectURL(url);
  }

  const selectedMilestone = data?.milestones?.[milestoneIdx];
  const currentKpi = data?.kpis?.[metric];
  const currentSeries = data?.series?.[metric] || [];

  return (
    <div className="min-h-screen bg-[#09090b] text-zinc-100 antialiased selection:bg-blue-500/30">
      {/* Top Navbar */}
      <header className="sticky top-0 z-20 border-b border-zinc-800/80 bg-[#09090b]/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600/20 text-blue-400 ring-1 ring-blue-500/30">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-semibold tracking-tight text-white">RoLytics</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ${
                    isLive
                      ? "bg-emerald-500/10 text-emerald-400 ring-emerald-500/20"
                      : "bg-blue-500/10 text-blue-400 ring-blue-500/20"
                  }`}
                >
                  {isLive ? data?.game_label || "Live Game" : "Demo Mode"}
                </span>
              </div>
              <p className="text-xs text-zinc-400">Deeper Roblox Developer Analytics</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {isLive && (
              <button
                onClick={() => loadDemo(sensitivity)}
                className="rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800"
              >
                Back to Demo
              </button>
            )}
            <select
              value={sensitivity}
              onChange={(e) => setSensitivity(Number(e.target.value))}
              className="rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-300 outline-none focus:border-blue-500"
            >
              <option value={2.5}>Sensitivity: Low (2.5σ)</option>
              <option value={2.0}>Sensitivity: Normal (2.0σ)</option>
              <option value={1.5}>Sensitivity: High (1.5σ)</option>
            </select>
            <button
              onClick={() => setShowConnect(true)}
              className="flex items-center gap-2 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white shadow-sm hover:bg-blue-500"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Connect Game
            </button>
          </div>
        </div>
      </header>

      {/* Connect Game Modal */}
      {showConnect && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-zinc-800 bg-zinc-950 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Connect Your Roblox Game</h2>
              <button onClick={() => setShowConnect(false)} className="text-zinc-400 hover:text-white">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mb-4 rounded-xl border border-blue-500/20 bg-blue-500/10 p-3.5 text-xs text-blue-200">
              <p className="mb-2">
                RoLytics only requests <strong>read-only</strong> analytics (`universe.analytics:read`). Your key stays
                in temporary browser memory and is never stored.
              </p>
              <a
                href={ROBLOX_PREFILL_URL}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 font-medium text-blue-400 underline hover:text-blue-300"
              >
                Create pre-filled read-only key on Roblox Creator Hub
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>

            <form onSubmit={handleConnectLive} className="space-y-3.5">
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-400">Universe ID</label>
                <input
                  type="text"
                  value={universeId}
                  onChange={(e) => setUniverseId(e.target.value)}
                  placeholder="e.g. 10790041346"
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-400">Read-Only Open Cloud API Key</label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="Paste key here..."
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-400">History Window</label>
                <select
                  value={daysBack}
                  onChange={(e) => setDaysBack(Number(e.target.value))}
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
                >
                  <option value={14}>Last 14 days</option>
                  <option value={30}>Last 30 days</option>
                  <option value={60}>Last 60 days</option>
                  <option value={90}>Last 90 days</option>
                </select>
              </div>

              {connectError && (
                <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">
                  {connectError}
                </div>
              )}

              <button
                type="submit"
                disabled={connectLoading}
                className="w-full rounded-lg bg-blue-600 py-2.5 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50"
              >
                {connectLoading ? "Fetching from Roblox Open Cloud..." : "Load Live Analytics"}
              </button>
            </form>
          </div>
        </div>
      )}

      <main className="mx-auto max-w-6xl px-6 py-8">
        {error && (
          <div className="mb-6 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
            {error}
          </div>
        )}

        {!data && !error && (
          <div className="py-24 text-center text-sm text-zinc-400">Loading analytics from FastAPI backend...</div>
        )}

        {data && (
          <>
            {/* Navigation Tabs */}
            <div className="mb-8 flex w-fit gap-1 rounded-xl border border-zinc-800/80 bg-zinc-900/70 p-1">
              {[
                { id: "overview", label: "Overview & Health", icon: TrendingUp },
                { id: "impact", label: "Update Impact & Devices", icon: Layers },
                { id: "report", label: "Weekly Report & AI", icon: Sparkles },
              ].map((t) => {
                const Icon = t.icon;
                const active = activeTab === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => setActiveTab(t.id as "overview" | "impact" | "report")}
                    className={`flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-medium transition ${
                      active
                        ? "bg-blue-600 text-white shadow-sm"
                        : "text-zinc-400 hover:bg-zinc-800/70 hover:text-zinc-200"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {t.label}
                  </button>
                );
              })}
            </div>

            {/* TAB 1: OVERVIEW & HEALTH */}
            {activeTab === "overview" && (
              <div className="space-y-6">
                <section className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-5">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-white">Automated Health Check</h2>
                    <span className="text-xs text-zinc-500">7-day rolling z-score + linear trend</span>
                  </div>
                  {data.days_available < 14 ? (
                    <div className="rounded-xl border border-blue-500/20 bg-blue-500/10 px-4 py-3 text-sm text-blue-200">
                      Needs at least 14 days of history to run statistical anomaly detection (currently{" "}
                      {data.days_available} day{data.days_available === 1 ? "" : "s"}).
                    </div>
                  ) : data.findings.length === 0 ? (
                    <div className="flex items-center gap-2 rounded-xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                      All tracked metrics and devices look healthy (within normal range).
                    </div>
                  ) : (
                    <div className="space-y-2.5">
                      {data.findings.map((f, i) => (
                        <div
                          key={i}
                          className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
                            f.severity === "alert"
                              ? "border-rose-500/25 bg-rose-500/10 text-rose-200"
                              : "border-emerald-500/25 bg-emerald-500/10 text-emerald-200"
                          }`}
                        >
                          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                          <span>{f.message.replace(/\*\*/g, "")}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                <div className="flex flex-wrap gap-2">
                  {(Object.keys(METRIC_META) as MetricKey[]).map((key) => (
                    <button
                      key={key}
                      onClick={() => setMetric(key)}
                      className={`rounded-lg border px-3.5 py-1.5 text-xs font-medium transition ${
                        metric === key
                          ? "border-blue-500/50 bg-blue-500/15 text-blue-300"
                          : "border-zinc-800 bg-zinc-900/60 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
                      }`}
                    >
                      {METRIC_META[key].label}
                    </button>
                  ))}
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  {[
                    { label: "Latest Day", value: formatMetric(currentKpi?.latest, metric) },
                    { label: "Last 7-Day Average", value: formatMetric(currentKpi?.avg_7d, metric) },
                    { label: "Period Peak", value: formatMetric(currentKpi?.peak, metric) },
                  ].map((card) => (
                    <div key={card.label} className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-5">
                      <p className="text-xs font-medium text-zinc-400">{card.label}</p>
                      <p className="mt-2 text-3xl font-semibold tracking-tight text-white">{card.value}</p>
                    </div>
                  ))}
                </div>

                <section className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-6">
                  <div className="mb-4 flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white">{METRIC_META[metric].label}</h3>
                    {data.milestones.length > 0 && (
                      <span className="text-xs text-orange-400">Dashed lines = logged game milestones</span>
                    )}
                  </div>
                  <div className="h-80 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={currentSeries} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                        <defs>
                          <linearGradient id="metricGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.35} />
                            <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.0} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                        <XAxis dataKey="date" stroke="#71717a" fontSize={11} minTickGap={24} />
                        <YAxis stroke="#71717a" fontSize={11} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#18181b",
                            border: "1px solid #27272a",
                            borderRadius: "10px",
                            fontSize: "12px",
                          }}
                        />
                        {data.milestones.map((m) => (
                          <ReferenceLine
                            key={m.date + m.label}
                            x={m.date}
                            stroke="#f97316"
                            strokeDasharray="4 4"
                            label={{ value: m.label, fill: "#fb923c", fontSize: 11, position: "insideTopRight" }}
                          />
                        ))}
                        <Area type="monotone" dataKey="value" stroke="#3b82f6" strokeWidth={2} fill="url(#metricGrad)" />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </section>
              </div>
            )}

            {/* TAB 2: UPDATE IMPACT & DEVICES */}
            {activeTab === "impact" && (
              <div className="space-y-6">
                {selectedMilestone ? (
                  <section className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-6">
                    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                      <div>
                        <h2 className="text-sm font-semibold text-white">
                          Update Impact Analysis (7 Days Before vs. 7 Days After)
                        </h2>
                        <p className="text-xs text-zinc-400">
                          Comparing full 7-day windows automatically balances Saturday/Sunday traffic spikes.
                        </p>
                      </div>
                      <select
                        value={milestoneIdx}
                        onChange={(e) => setMilestoneIdx(Number(e.target.value))}
                        className="rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-xs text-zinc-200 outline-none focus:border-blue-500"
                      >
                        {data.milestones.map((m, idx) => (
                          <option key={m.date + m.label} value={idx}>
                            {m.date} — {m.label} ({m.category})
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                      {(Object.keys(METRIC_META) as MetricKey[]).map((mKey) => {
                        const imp = selectedMilestone.metric_impact[mKey];
                        const positive = (imp?.pct_change ?? 0) >= 0;
                        return (
                          <div key={mKey} className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-4">
                            <p className="text-xs text-zinc-400">{METRIC_META[mKey].short}</p>
                            <p className="mt-1.5 text-2xl font-semibold text-white">
                              {imp ? formatMetric(imp.after_avg, mKey) : "—"}
                            </p>
                            {imp && (
                              <span
                                className={`mt-2 inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ${
                                  positive ? "bg-emerald-500/15 text-emerald-400" : "bg-rose-500/15 text-rose-400"
                                }`}
                              >
                                {positive ? (
                                  <ArrowUpRight className="h-3.5 w-3.5" />
                                ) : (
                                  <ArrowDownRight className="h-3.5 w-3.5" />
                                )}
                                {imp.pct_change > 0 ? `+${imp.pct_change}%` : `${imp.pct_change}%`} vs prior 7d
                              </span>
                            )}
                          </div>
                        );
                      })}
                    </div>

                    <h3 className="mb-3 mt-6 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                      DAU Impact by Device
                    </h3>
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                      {Object.entries(selectedMilestone.device_impact).map(([dev, imp]) => {
                        const positive = (imp?.pct_change ?? 0) >= 0;
                        return (
                          <div key={dev} className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-4">
                            <p className="text-xs text-zinc-400">{dev}</p>
                            <p className="mt-1 text-xl font-semibold text-white">
                              {imp ? `${Math.round(imp.after_avg).toLocaleString()} DAU` : "—"}
                            </p>
                            {imp && (
                              <span
                                className={`mt-2 inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ${
                                  positive ? "bg-emerald-500/15 text-emerald-400" : "bg-rose-500/15 text-rose-400"
                                }`}
                              >
                                {imp.pct_change > 0 ? `+${imp.pct_change}%` : `${imp.pct_change}%`}
                              </span>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </section>
                ) : (
                  <div className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-6 text-sm text-zinc-400">
                    No milestones logged for this game yet. Switch to Demo Mode to explore Update Impact Cards.
                  </div>
                )}

                <section className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-6">
                  <h3 className="mb-4 text-sm font-semibold text-white">Daily Active Users by Device</h3>
                  {data.devices_series.length > 0 ? (
                    <div className="h-80 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={data.devices_series} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                          <XAxis dataKey="date" stroke="#71717a" fontSize={11} minTickGap={24} />
                          <YAxis stroke="#71717a" fontSize={11} />
                          <Tooltip
                            contentStyle={{
                              backgroundColor: "#18181b",
                              border: "1px solid #27272a",
                              borderRadius: "10px",
                              fontSize: "12px",
                            }}
                          />
                          <Legend />
                          <Line type="monotone" dataKey="Phone" stroke="#3b82f6" strokeWidth={2} dot={false} />
                          <Line type="monotone" dataKey="Computer" stroke="#10b981" strokeWidth={2} dot={false} />
                          <Line type="monotone" dataKey="Tablet" stroke="#f59e0b" strokeWidth={2} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <p className="text-sm text-zinc-500">No device breakdown data returned for this period.</p>
                  )}
                </section>
              </div>
            )}

            {/* TAB 3: WEEKLY REPORT & AI */}
            {activeTab === "report" && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <section className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-6">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-white">Weekly Health Report</h2>
                    <button
                      onClick={handleDownloadReport}
                      className="flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download .md
                    </button>
                  </div>
                  <pre className="whitespace-pre-wrap rounded-xl border border-zinc-800 bg-zinc-950 p-4 font-sans text-sm leading-relaxed text-zinc-300">
                    {data.weekly_report_md}
                  </pre>
                </section>

                <section className="rounded-2xl border border-zinc-800/80 bg-zinc-900/50 p-6">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
                      <Sparkles className="h-4 w-4 text-blue-400" />
                      Grounded AI Action Plan
                    </h2>
                    <button
                      onClick={handleGenerateAI}
                      disabled={aiLoading}
                      className="rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-blue-500 disabled:opacity-50"
                    >
                      {aiLoading ? "Generating..." : "Generate Action Plan"}
                    </button>
                  </div>
                  <p className="mb-4 text-xs text-zinc-400">
                    Powered by your verified Python diagnostics—reads only the confirmed report on the left.
                  </p>
                  {aiError && (
                    <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
                      {aiError}
                    </div>
                  )}
                  {aiPlan ? (
                    <div className="whitespace-pre-wrap rounded-xl border border-blue-500/20 bg-blue-500/5 p-4 text-sm leading-relaxed text-zinc-200">
                      {aiPlan}
                    </div>
                  ) : (
                    <div className="rounded-xl border border-dashed border-zinc-800 p-8 text-center text-xs text-zinc-500">
                      Click &ldquo;Generate Action Plan&rdquo; to turn your verified stats into a 3-bullet priority list.
                    </div>
                  )}
                </section>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
