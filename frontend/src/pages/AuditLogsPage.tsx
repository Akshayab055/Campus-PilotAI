import React, { useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import { api } from "../api/client";

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState("ALL");

  useEffect(() => {
    api.get("/audit-logs", { params: { status: statusFilter } }).then((res) => {
      setLogs(res.data.items);
    });
  }, [statusFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-indigo-600" />
            Security & Audit Logs
          </h1>
          <p className="text-sm text-slate-500">
            Immutable record of every agent action, tool invocation, decision explanation, and external resource ID.
          </p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
        >
          <option value="ALL">All Statuses</option>
          <option value="success">Success</option>
          <option value="pending_approval">Pending Approval</option>
          <option value="failed">Failed</option>
          <option value="skipped">Skipped</option>
          <option value="info">Info</option>
        </select>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-x-auto shadow-sm">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
            <tr>
              <th className="px-4 py-3 font-medium">Timestamp</th>
              <th className="px-4 py-3 font-medium">Workflow</th>
              <th className="px-4 py-3 font-medium">Action & Tool</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium">Duration</th>
              <th className="px-4 py-3 font-medium">Decision Explanation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
            {logs.map((l) => (
              <tr key={l.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="px-4 py-3 text-slate-400 whitespace-nowrap">
                  {new Date(l.created_at).toLocaleString()}
                </td>
                <td className="px-4 py-3 font-mono">{l.workflow_run_id ? `#${l.workflow_run_id}` : "-"}</td>
                <td className="px-4 py-3">
                  <div className="font-semibold text-slate-800 dark:text-slate-200">{l.action}</div>
                  <div className="font-mono text-[11px] text-indigo-600 dark:text-indigo-400">{l.tool_used}</div>
                </td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full font-semibold capitalize ${
                    l.execution_status === "success"
                      ? "bg-emerald-50 text-emerald-700"
                      : l.execution_status === "failed"
                      ? "bg-red-50 text-red-700"
                      : l.execution_status === "pending_approval"
                      ? "bg-amber-50 text-amber-700"
                      : "bg-slate-100 text-slate-600"
                  }`}>
                    {l.execution_status.replace("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-3 text-slate-500">{l.duration_ms ? `${l.duration_ms}ms` : "-"}</td>
                <td className="px-4 py-3 text-slate-600 dark:text-slate-300 max-w-md">
                  {l.error_details ? <span className="text-red-600">{l.error_details}</span> : l.decision_explanation}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
