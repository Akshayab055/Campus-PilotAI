import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Bot,
  Briefcase,
  CheckCircle2,
  Clock,
  Inbox,
  Play,
  ShieldAlert,
  Sparkles,
  Upload,
  Users,
  Zap,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import toast from "react-hot-toast";
import { api } from "../api/client";
import { useAppContext } from "../context/AppContext";

export const OverviewPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const { settings } = useAppContext();
  const navigate = useNavigate();

  const loadDashboard = async () => {
    try {
      const res = await api.get("/dashboard");
      setData(res.data);
    } catch {
      toast.error("Failed to load dashboard metrics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
    const refresh = setInterval(loadDashboard, 15000);
    return () => clearInterval(refresh);
  }, []);

  if (loading || !data) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-24 rounded-xl bg-slate-200 dark:bg-slate-800" />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[...Array(8)].map((_, i) => (
            <div key={i} className="h-28 rounded-xl bg-slate-200 dark:bg-slate-800" />
          ))}
        </div>
      </div>
    );
  }

  const m = data.metrics;
  const kpiCards = [
    { label: "Total Recruitment Drives", value: m.total_drives, sub: "Active & planned", icon: Briefcase, color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/60 dark:text-indigo-300" },
    { label: "Total Student Records", value: m.total_students, sub: "Verified directory", icon: Users, color: "text-blue-600 bg-blue-50 dark:bg-blue-950/60 dark:text-blue-300" },
    { label: "Eligible Students", value: m.eligible_students, sub: "Unique matched candidates", icon: CheckCircle2, color: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60 dark:text-emerald-300" },
    { label: "Automated Actions", value: m.automated_actions_completed, sub: "Completed workflow steps", icon: Zap, color: "text-violet-600 bg-violet-50 dark:bg-violet-950/60 dark:text-violet-300" },
    { label: "Pending Approvals", value: m.pending_approvals, sub: "Coordinator review gates", icon: ShieldAlert, color: "text-amber-600 bg-amber-50 dark:bg-amber-950/60 dark:text-amber-300" },
    { label: "Measured Automation Time", value: `${m.measured_automation_seconds}s`, sub: `Across ${m.completed_workflows} completed run(s)`, icon: Clock, color: "text-sky-600 bg-sky-50 dark:bg-sky-950/60 dark:text-sky-300" },
    { label: "Estimated Time Saved", value: `${m.measured_time_saved_minutes} min`, sub: `vs ${m.estimated_manual_baseline_minutes}m est. manual/drive`, icon: Sparkles, color: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60 dark:text-emerald-300" },
    { label: "Workflow Success Rate", value: `${m.workflow_success_rate}%`, sub: `${m.unprocessed_emails} unprocessed emails`, icon: Activity, color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/60 dark:text-indigo-300" },
  ];

  return (
    <div className="space-y-6">
      {/* Welcome Banner + Quick Actions */}
      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">
              Welcome back, {data.coordinator_name}
            </h1>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
              Agent {data.agent_status}
            </span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            One recruitment email. One intelligent agent. An entire workflow automated — running in{" "}
            <span className="font-medium text-slate-700 dark:text-slate-200">
              {settings?.execution_mode === "live" ? "Live Google Workspace Mode" : "Sandbox Demo Mode"}
            </span>
            .
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => navigate("/agent")}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium transition-colors"
          >
            <Bot className="w-4 h-4" />
            Run AI Agent
          </button>
          <button
            onClick={() => navigate("/students?import=true")}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 text-sm font-medium transition-colors"
          >
            <Upload className="w-4 h-4" />
            Import Students
          </button>
          <button
            onClick={() => navigate("/inbox")}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 text-sm font-medium transition-colors"
          >
            <Inbox className="w-4 h-4" />
            Process Recruitment Email
          </button>
          <button
            onClick={() => navigate("/workflows")}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-amber-300 dark:border-amber-700 bg-amber-50/70 dark:bg-amber-950/30 text-amber-800 dark:text-amber-300 text-sm font-medium transition-colors"
          >
            <ShieldAlert className="w-4 h-4" />
            Pending Approvals ({m.pending_approvals})
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm"
            >
              <div className="flex items-start justify-between">
                <div>
                  <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{card.label}</div>
                  <div className="text-2xl font-bold text-slate-900 dark:text-white mt-1">{card.value}</div>
                  <div className="text-xs text-slate-400 mt-1">{card.sub}</div>
                </div>
                <div className={`p-2.5 rounded-lg ${card.color}`}>
                  <Icon className="w-5 h-5" />
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recruitment Activity Line Chart */}
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
            Recruitment Activity (Eligible vs Registered)
          </h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.charts.recruitment_activity}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" opacity={0.4} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="eligible" stroke="#4f46e5" strokeWidth={2.5} name="Eligible" />
                <Line type="monotone" dataKey="registered" stroke="#10b981" strokeWidth={2.5} name="Registered" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Eligibility Distribution Donut */}
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
            Eligibility Distribution
          </h2>
          <div className="h-60 flex flex-col items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.charts.eligibility_distribution}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={3}
                >
                  {data.charts.eligibility_distribution.map((entry: any, idx: number) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
            <div className="flex items-center gap-4 text-xs mt-1">
              {data.charts.eligibility_distribution.map((e: any) => (
                <div key={e.name} className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: e.color }} />
                  <span className="text-slate-600 dark:text-slate-300">
                    {e.name} ({e.value})
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Department-wise Eligibility Bar Chart */}
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
            Department-wise Eligibility
          </h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.department_eligibility}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" opacity={0.4} />
                <XAxis dataKey="department" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="eligible" fill="#4f46e5" name="Eligible" radius={[4, 4, 0, 0]} />
                <Bar dataKey="requires_review" fill="#f59e0b" name="Review" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Grid: Recent Drives, Deadlines, Timeline & Integrations */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Recent Drives Table */}
        <div className="xl:col-span-2 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Recent Recruitment Drives</h2>
            <button
              onClick={() => navigate("/drives")}
              className="text-xs font-medium text-indigo-600 hover:text-indigo-700 inline-flex items-center gap-1"
            >
              View all <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-slate-500 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="pb-2.5 font-medium">Company</th>
                  <th className="pb-2.5 font-medium">Role</th>
                  <th className="pb-2.5 font-medium">Eligible</th>
                  <th className="pb-2.5 font-medium">Registered</th>
                  <th className="pb-2.5 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.recent_drives.map((d: any) => (
                  <tr key={d.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 font-medium text-slate-900 dark:text-white flex items-center gap-2.5">
                      <span className="w-7 h-7 rounded-lg bg-indigo-100 dark:bg-indigo-900/50 text-indigo-700 dark:text-indigo-300 text-xs font-bold flex items-center justify-center">
                        {d.company_initials}
                      </span>
                      {d.company_name}
                    </td>
                    <td className="py-3 text-slate-600 dark:text-slate-300">{d.job_role}</td>
                    <td className="py-3 font-semibold text-emerald-600">{d.eligible_count}</td>
                    <td className="py-3 text-slate-600 dark:text-slate-300">{d.registration_count}</td>
                    <td className="py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-medium capitalize ${
                          d.workflow_status === "active"
                            ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                            : d.workflow_status === "pending_approval"
                            ? "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
                            : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        {d.workflow_status.replace("_", " ")}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Upcoming Deadlines + Integrations */}
        <div className="space-y-6">
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">Upcoming Deadlines</h2>
            {data.upcoming_deadlines.length === 0 ? (
              <p className="text-xs text-slate-400">No upcoming deadlines scheduled.</p>
            ) : (
              <div className="space-y-3">
                {data.upcoming_deadlines.map((dl: any) => (
                  <div key={dl.drive_id} className="flex items-center justify-between text-xs">
                    <div>
                      <div className="font-medium text-slate-800 dark:text-slate-200">{dl.company_name}</div>
                      <div className="text-slate-400">{dl.job_role}</div>
                    </div>
                    <span className="px-2 py-1 rounded-md bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 font-medium">
                      {dl.days_remaining}d left
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Integration Status</h2>
              <button
                onClick={() => navigate("/integrations")}
                className="text-xs text-indigo-600 hover:underline"
              >
                Configure
              </button>
            </div>
            <div className="space-y-2.5">
              {data.integrations.map((intg: any) => (
                <div key={intg.provider} className="flex items-center justify-between text-xs">
                  <span className="text-slate-700 dark:text-slate-300">{intg.display_name}</span>
                  <span
                    className={`px-2 py-0.5 rounded-full font-medium capitalize ${
                      intg.is_connected
                        ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                        : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                    }`}
                  >
                    {intg.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Live Agent Activity Timeline */}
      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Live Agent Activity Timeline</h2>
          <button
            onClick={() => navigate("/audit-logs")}
            className="text-xs text-indigo-600 hover:underline"
          >
            Full Audit Logs
          </button>
        </div>
        <div className="space-y-3">
          {data.activity_timeline.map((item: any) => (
            <div key={item.id} className="flex items-start gap-3 text-xs border-l-2 border-indigo-500 pl-3 py-0.5">
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-800 dark:text-slate-200">{item.action}</span>
                  <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 font-mono text-[10px]">
                    {item.tool_used}
                  </span>
                </div>
                <p className="text-slate-500 dark:text-slate-400 mt-0.5">{item.explanation}</p>
              </div>
              <span className="text-slate-400 shrink-0">
                {new Date(item.created_at).toLocaleTimeString()}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
