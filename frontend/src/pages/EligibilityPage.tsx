import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Cpu, RefreshCw, Search, XCircle } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const EligibilityPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [drives, setDrives] = useState<any[]>([]);
  const [driveId, setDriveId] = useState<string>(searchParams.get("drive_id") || "");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.get("/recruitment").then((res) => {
      setDrives(res.data.items);
      if (!driveId && res.data.items.length > 0) {
        setDriveId(String(res.data.items[0].id));
      }
    });
  }, []);

  const evaluate = async (recalculate = false) => {
    if (!driveId) return;
    const res = await api.post("/eligibility/evaluate", null, {
      params: { drive_id: driveId, status_filter: statusFilter, search: search || undefined, recalculate },
    });
    setData(res.data);
    if (recalculate) toast.success("Eligibility deterministically recalculated");
  };

  useEffect(() => {
    evaluate(false);
  }, [driveId, statusFilter, search]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Cpu className="w-5 h-5 text-indigo-600" />
            Deterministic Eligibility Engine
          </h1>
          <p className="text-sm text-slate-500">
            Rule-based verification of every student against company requirements with human-readable explanations.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <select
            value={driveId}
            onChange={(e) => setDriveId(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            {drives.map((d) => (
              <option key={d.id} value={d.id}>
                {d.company_name} — {d.job_role}
              </option>
            ))}
          </select>
          <button
            onClick={() => evaluate(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium"
          >
            <RefreshCw className="w-4 h-4" /> Recalculate
          </button>
        </div>
      </div>

      {data?.summary && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <div className="bg-white dark:bg-slate-900 rounded-xl border p-4">
            <div className="text-xs text-slate-500">Total Evaluated</div>
            <div className="text-2xl font-bold mt-1">{data.summary.total}</div>
          </div>
          <div className="bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900 rounded-xl p-4">
            <div className="text-xs text-emerald-700 dark:text-emerald-300">Eligible</div>
            <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-300 mt-1">{data.summary.eligible_count}</div>
          </div>
          <div className="bg-slate-50 dark:bg-slate-900 border rounded-xl p-4">
            <div className="text-xs text-slate-500">Ineligible</div>
            <div className="text-2xl font-bold mt-1">{data.summary.ineligible_count}</div>
          </div>
          <div className="bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 rounded-xl p-4">
            <div className="text-xs text-amber-700 dark:text-amber-300">Requires Review</div>
            <div className="text-2xl font-bold text-amber-700 dark:text-amber-300 mt-1">{data.summary.requires_review_count}</div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            placeholder="Filter by student name, reg #, or department..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
        >
          <option value="ALL">All Classifications</option>
          <option value="eligible">Eligible</option>
          <option value="ineligible">Ineligible</option>
          <option value="requires_review">Requires Review</option>
        </select>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 divide-y divide-slate-100 dark:divide-slate-800 shadow-sm">
        {(data?.results || []).map((r: any) => (
          <div key={r.student_id} className="p-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
            <div>
              <div className="flex items-center gap-2.5">
                {r.status === "eligible" ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : r.status === "requires_review" ? (
                  <AlertTriangle className="w-4 h-4 text-amber-500" />
                ) : (
                  <XCircle className="w-4 h-4 text-slate-400" />
                )}
                <span className="font-semibold text-sm text-slate-900 dark:text-white">{r.name}</span>
                <span className="text-xs font-mono text-slate-400">{r.reg_number}</span>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                  {r.department} • CGPA {r.cgpa ?? "Missing"} • Backlogs {r.active_backlogs} • Batch {r.graduation_year}
                </span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300 mt-1.5 ml-6">{r.explanation}</p>
            </div>
            <span
              className={`px-2.5 py-1 rounded-full text-xs font-semibold capitalize self-start lg:self-center shrink-0 ${
                r.status === "eligible"
                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                  : r.status === "requires_review"
                  ? "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
                  : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
              }`}
            >
              {r.status.replace("_", " ")}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};
