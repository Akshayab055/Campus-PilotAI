import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, FileCheck2, RefreshCw, UserPlus } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const RegistrationsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [drives, setDrives] = useState<any[]>([]);
  const [driveId, setDriveId] = useState(searchParams.get("drive_id") || "");
  const [data, setData] = useState<any>(null);
  const [form, setForm] = useState({
    student_name: "Akshaya B",
    reg_number: "23AIDS001",
    email: "akshaya.b@campus-demo.edu",
    department: "AI&DS",
    cgpa: "8.29",
    confirmed_participation: true,
  });

  useEffect(() => {
    api.get("/recruitment").then((res) => {
      setDrives(res.data.items);
      if (!driveId && res.data.items.length > 0) setDriveId(String(res.data.items[0].id));
    });
  }, []);

  const loadRegistrations = async () => {
    if (!driveId) return;
    const res = await api.get("/registrations", { params: { drive_id: driveId } });
    setData(res.data);
  };

  useEffect(() => {
    loadRegistrations();
  }, [driveId]);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/registrations", {
        ...form,
        drive_id: Number(driveId),
        cgpa: form.cgpa ? parseFloat(form.cgpa) : null,
      });
      toast.success("Registration verified and confirmed!");
      loadRegistrations();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Registration rejected");
    }
  };

  const handleSyncForms = async () => {
    try {
      const res = await api.post(`/registrations/sync-forms?drive_id=${driveId}`);
      toast.success(`Synced ${res.data.responses_fetched} Google Form response(s)`);
      loadRegistrations();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "No Google Form linked to this drive");
    }
  };

  const stats = data?.stats;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <FileCheck2 className="w-5 h-5 text-indigo-600" />
            Registration Management
          </h1>
          <p className="text-sm text-slate-500">
            Eligible-only local registration portal, duplicate guard, and Google Forms response synchronization.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <select
            value={driveId}
            onChange={(e) => setDriveId(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            {drives.map((d) => (
              <option key={d.id} value={d.id}>{d.company_name} — {d.job_role}</option>
            ))}
          </select>
          <button
            onClick={handleSyncForms}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm font-medium"
          >
            <RefreshCw className="w-4 h-4" /> Sync Google Forms
          </button>
        </div>
      </div>

      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="bg-white dark:bg-slate-900 rounded-xl border p-4">
            <div className="text-xs text-slate-500">Eligible Students</div>
            <div className="text-2xl font-bold mt-1">{stats.eligible_count}</div>
          </div>
          <div className="bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900 rounded-xl p-4">
            <div className="text-xs text-emerald-700 dark:text-emerald-300">Registered</div>
            <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-300 mt-1">{stats.registered_count}</div>
          </div>
          <div className="bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 rounded-xl p-4">
            <div className="text-xs text-amber-700 dark:text-amber-300">Pending Registration</div>
            <div className="text-2xl font-bold text-amber-700 dark:text-amber-300 mt-1">{stats.pending_count}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 rounded-xl border p-4">
            <div className="text-xs text-slate-500">Conversion Rate</div>
            <div className="text-2xl font-bold text-indigo-600 mt-1">{stats.registration_percentage}%</div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Local Registration Form */}
        <form
          onSubmit={handleRegister}
          className="lg:col-span-5 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 space-y-3 shadow-sm"
        >
          <div className="flex items-center gap-2 font-semibold text-sm mb-2">
            <UserPlus className="w-4 h-4 text-indigo-600" />
            Student Registration Form (Eligibility Validated)
          </div>
          <input required placeholder="Student Name" value={form.student_name} onChange={(e) => setForm({ ...form, student_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <input required placeholder="Registration Number" value={form.reg_number} onChange={(e) => setForm({ ...form, reg_number: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <input required type="email" placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          <div className="grid grid-cols-2 gap-2">
            <input required placeholder="Department" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
            <input placeholder="CGPA" value={form.cgpa} onChange={(e) => setForm({ ...form, cgpa: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm" />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 pt-1">
            <input
              type="checkbox"
              checked={form.confirmed_participation}
              onChange={(e) => setForm({ ...form, confirmed_participation: e.target.checked })}
            />
            I confirm my participation in all selection rounds
          </label>
          <button type="submit" className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold">
            Submit Registration
          </button>
        </form>

        {/* Department Breakdown & Registered Table */}
        <div className="lg:col-span-7 space-y-4">
          {stats?.department_breakdown?.length > 0 && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-4">
              <div className="text-xs font-semibold text-slate-500 mb-2">Department-wise Registration Count</div>
              <div className="flex flex-wrap gap-3">
                {stats.department_breakdown.map((d: any) => (
                  <div key={d.department} className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800/60 text-xs">
                    <span className="font-semibold">{d.department}:</span> {d.registered} / {d.eligible}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
                <tr>
                  <th className="px-4 py-3 font-medium">Student</th>
                  <th className="px-4 py-3 font-medium">Reg #</th>
                  <th className="px-4 py-3 font-medium">Dept</th>
                  <th className="px-4 py-3 font-medium">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(data?.items || []).length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-slate-400 text-xs">
                      No registrations recorded yet for this drive.
                    </td>
                  </tr>
                ) : (
                  data.items.map((r: any) => (
                    <tr key={r.id}>
                      <td className="px-4 py-3 font-medium flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        {r.student_name}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">{r.reg_number}</td>
                      <td className="px-4 py-3">{r.department}</td>
                      <td className="px-4 py-3 text-xs text-slate-500">{r.source}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
