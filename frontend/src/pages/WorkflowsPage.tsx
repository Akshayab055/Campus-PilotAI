import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, ArrowRight, CheckCircle2, Clock, RefreshCw, ShieldAlert, XCircle } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const WorkflowsPage: React.FC = () => {
  const [runs, setRuns] = useState<any[]>([]);
  const navigate = useNavigate();

  const loadRuns = async () => {
    const res = await api.get("/workflows");
    setRuns(res.data.items);
  };

  useEffect(() => {
    loadRuns();
  }, []);

  const handleRetry = async (id: number) => {
    await api.post(`/workflows/${id}/retry`);
    toast.success(`Retried workflow #${id}`);
    loadRuns();
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <Activity className="w-5 h-5 text-indigo-600" />
          Persistent Workflow Runs
        </h1>
        <p className="text-sm text-slate-500">
          SQLite-persisted execution runs with idempotency keys, approval gates, and failure recovery.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-x-auto shadow-sm">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
            <tr>
              <th className="px-4 py-3 font-medium">Run ID</th>
              <th className="px-4 py-3 font-medium">Type & Target</th>
              <th className="px-4 py-3 font-medium">Mode</th>
              <th className="px-4 py-3 font-medium">Progress</th>
              <th className="px-4 py-3 font-medium">Duration</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {runs.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-slate-400">
                  No workflow runs yet. Click <strong>Run Live Demo</strong> to execute an end-to-end workflow.
                </td>
              </tr>
            ) : (
              runs.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-mono font-semibold">#{r.id}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900 dark:text-white">
                      {r.company_name || r.email_subject || "Recruitment Workflow"}
                    </div>
                    <div className="text-xs text-slate-400 capitalize">{r.workflow_type.replace("_", " ")}</div>
                  </td>
                  <td className="px-4 py-3 text-xs uppercase font-medium">
                    {r.execution_mode} {r.autopilot_enabled ? "• Autopilot" : "• Review"}
                  </td>
                  <td className="px-4 py-3">{r.progress_percentage}%</td>
                  <td className="px-4 py-3 text-xs">{r.duration_seconds ? `${r.duration_seconds}s` : "-"}</td>
                  <td className="px-4 py-3">
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium capitalize bg-slate-100 dark:bg-slate-800">
                      {r.status === "completed" && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />}
                      {r.status === "waiting_approval" && <ShieldAlert className="w-3.5 h-3.5 text-amber-500" />}
                      {r.status === "failed" && <XCircle className="w-3.5 h-3.5 text-red-500" />}
                      {r.status === "running" && <Clock className="w-3.5 h-3.5 text-blue-500" />}
                      {r.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right space-x-3">
                    {r.status === "failed" && (
                      <button onClick={() => handleRetry(r.id)} className="text-xs text-red-600 font-medium inline-flex items-center gap-1">
                        <RefreshCw className="w-3 h-3" /> Retry
                      </button>
                    )}
                    <button
                      onClick={() => navigate(`/agent?run_id=${r.id}`)}
                      className="text-xs text-indigo-600 font-semibold inline-flex items-center gap-1"
                    >
                      Inspect <ArrowRight className="w-3 h-3" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
