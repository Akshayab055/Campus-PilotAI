import React, { useEffect, useState } from "react";
import { BarChart3, Clock, Save } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const AnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [manualMins, setManualMins] = useState("0");
  const [baselineType, setBaselineType] = useState<"estimated" | "measured">("estimated");

  const loadAnalytics = async () => {
    const res = await api.get("/analytics");
    setData(res.data);
    setManualMins(String(res.data.kpis.manual_completion_minutes));
    setBaselineType(res.data.kpis.manual_baseline_type);
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  const handleSaveBaseline = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.put("/settings", { manual_completion_minutes: Number(manualMins), manual_baseline_type: baselineType });
    } catch (error: any) {
      toast.error(error.response?.data?.detail?.[0]?.msg || "Could not update the baseline.");
      return;
    }
    toast.success("Manual baseline updated and time savings recalculated");
    loadAnalytics();
  };

  if (!data) return <div className="h-48 rounded-xl bg-slate-200 dark:bg-slate-800 animate-pulse" />;

  const k = data.kpis;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-indigo-600" />
            Analytics & Measurable Impact
          </h1>
          <p className="text-sm text-slate-500">
            {data.execution_mode === "live" ? "Live" : "Sandbox"} workflows and the coordinator-entered manual baseline.
          </p>
        </div>

        <form onSubmit={handleSaveBaseline} className="flex items-center gap-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-2.5">
          <Clock className="w-4 h-4 text-slate-400 ml-1" />
          <label className="text-xs text-slate-500">Manual Baseline (min):</label>
          <input
            type="number"
            step="0.5"
            min="0"
            max="600"
            aria-label="Manual baseline in minutes"
            required
            value={manualMins}
            onChange={(e) => setManualMins(e.target.value)}
            className="w-20 px-2 py-1 rounded border border-slate-200 dark:border-slate-700 text-sm bg-transparent"
          />
          <select aria-label="Baseline source" value={baselineType}
            onChange={(event) => setBaselineType(event.target.value === "measured" ? "measured" : "estimated")}
            className="rounded border px-2 py-1 text-xs bg-transparent">
            <option value="estimated">Estimated</option>
            <option value="measured">Measured</option>
          </select>
          <button type="submit" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold">
            <Save className="w-3.5 h-3.5" /> Update
          </button>
        </form>
      </div>

      {/* KPI Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        <div className="bg-white dark:bg-slate-900 rounded-xl border p-4">
          <div className="text-xs text-slate-500">Processed Emails</div>
          <div className="text-2xl font-bold mt-1">{k.processed_emails}</div>
        </div>
        <div className="bg-white dark:bg-slate-900 rounded-xl border p-4">
          <div className="text-xs text-slate-500">Workflows (Pass / Fail)</div>
          <div className="text-2xl font-bold mt-1 text-emerald-600">
            {k.successful_workflows} <span className="text-slate-400 text-base">/ {k.failed_workflows}</span>
          </div>
        </div>
        <div className="bg-white dark:bg-slate-900 rounded-xl border p-4">
          <div className="text-xs text-slate-500">Measured Avg Duration</div>
          <div className="text-2xl font-bold mt-1">{k.avg_workflow_duration_seconds}s</div>
        </div>
        <div className="bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900 rounded-xl p-4">
          <div className="text-xs text-emerald-700 dark:text-emerald-300">Time Saved / Drive</div>
          <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-300 mt-1">
            {k.time_saved_per_workflow_minutes}m ({k.percentage_time_saved}%)
          </div>
        </div>
        <div className="bg-white dark:bg-slate-900 rounded-xl border p-4">
          <div className="text-xs text-slate-500">Labeled Eligibility Accuracy</div>
          <div className="text-2xl font-bold text-indigo-600 mt-1">
            {k.eligibility_accuracy_percentage}% <span className="text-xs font-normal text-slate-400">({k.eligibility_benchmark_cases} cases)</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 rounded-xl border p-5">
          <h2 className="text-sm font-semibold mb-4">Before vs After Automation (Minutes per Stage)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.before_after_comparison}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="manual_min" fill="#94a3b8" name={`${k.manual_baseline_type === "measured" ? "Measured" : "Estimated"} manual (min)`} radius={[4, 4, 0, 0]} />
                <Bar dataKey="automated_min" fill="#4f46e5" name="CampusPilot AI (min)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-xl border p-5">
          <h2 className="text-sm font-semibold mb-4">Workflow Execution Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.workflow_distribution} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85}>
                  {data.workflow_distribution.map((entry: any, i: number) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
