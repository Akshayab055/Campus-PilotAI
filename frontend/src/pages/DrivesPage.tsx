import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Archive,
  Briefcase,
  Download,
  FileSpreadsheet,
  GitCompare,
  LayoutGrid,
  List,
  Plus,
  RefreshCw,
} from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const DrivesPage: React.FC = () => {
  const [drives, setDrives] = useState<any[]>([]);
  const [view, setView] = useState<"table" | "cards">("table");
  const [selectedDrive, setSelectedDrive] = useState<any>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    company_name: "",
    job_role: "",
    salary_package: "",
    min_cgpa: "7.0",
    max_active_backlogs: "0",
    eligible_departments: "CSE, IT, AI&DS",
    venue: "Placement Seminar Hall",
  });
  const navigate = useNavigate();

  const fetchDrives = async () => {
    const res = await api.get("/recruitment");
    setDrives(res.data.items);
  };

  useEffect(() => {
    fetchDrives();
  }, []);

  const openDetails = async (id: number) => {
    const res = await api.get(`/recruitment/${id}`);
    setSelectedDrive(res.data);
  };

  const handleRecalculate = async (id: number) => {
    const res = await api.post(`/recruitment/${id}/recalculate`);
    toast.success(`Eligibility recalculated: ${res.data.eligible_count} eligible`);
    fetchDrives();
    if (selectedDrive?.id === id) openDetails(id);
  };

  const handleArchive = async (id: number) => {
    await api.put(`/recruitment/${id}`, { is_archived: true, workflow_status: "archived" });
    toast.success("Drive archived");
    setSelectedDrive(null);
    fetchDrives();
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/recruitment", {
        company_name: form.company_name,
        job_role: form.job_role,
        salary_package: form.salary_package,
        min_cgpa: form.min_cgpa ? parseFloat(form.min_cgpa) : null,
        max_active_backlogs: form.max_active_backlogs ? parseInt(form.max_active_backlogs, 10) : null,
        eligible_departments: form.eligible_departments.split(",").map((s) => s.trim()).filter(Boolean),
        venue: form.venue,
      });
      toast.success("Recruitment drive created & eligibility evaluated");
      setShowCreate(false);
      fetchDrives();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to create drive");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Recruitment Drives</h1>
          <p className="text-sm text-slate-500">
            Manage company drives, eligibility criteria, registration forms, spreadsheets, and change history.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <div className="flex rounded-lg border border-slate-200 dark:border-slate-700 overflow-hidden bg-white dark:bg-slate-900">
            <button
              onClick={() => setView("table")}
              className={`p-2 ${view === "table" ? "bg-indigo-50 text-indigo-600 dark:bg-indigo-950" : "text-slate-500"}`}
              title="Table view"
            >
              <List className="w-4 h-4" />
            </button>
            <button
              onClick={() => setView("cards")}
              className={`p-2 ${view === "cards" ? "bg-indigo-50 text-indigo-600 dark:bg-indigo-950" : "text-slate-500"}`}
              title="Card view"
            >
              <LayoutGrid className="w-4 h-4" />
            </button>
          </div>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
          >
            <Plus className="w-4 h-4" />
            Create Drive
          </button>
        </div>
      </div>

      {view === "table" ? (
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-x-auto shadow-sm">
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
              <tr>
                <th className="px-4 py-3 font-medium">Company & Role</th>
                <th className="px-4 py-3 font-medium">Salary</th>
                <th className="px-4 py-3 font-medium">Departments</th>
                <th className="px-4 py-3 font-medium">Eligible</th>
                <th className="px-4 py-3 font-medium">Registered</th>
                <th className="px-4 py-3 font-medium">Deadline</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {drives.map((d) => (
                <tr key={d.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <span className="w-8 h-8 rounded-lg bg-indigo-100 dark:bg-indigo-900/50 text-indigo-700 dark:text-indigo-300 font-bold text-xs flex items-center justify-center shrink-0">
                        {d.company_initials}
                      </span>
                      <div>
                        <div className="font-semibold text-slate-900 dark:text-white">{d.company_name}</div>
                        <div className="text-xs text-slate-500">{d.job_role}</div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{d.salary_package || "TBD"}</td>
                  <td className="px-4 py-3 text-xs text-slate-500 max-w-[180px] truncate">
                    {d.no_restrictions ? "All (Open)" : (d.eligible_departments || []).join(", ") || "All"}
                  </td>
                  <td className="px-4 py-3 font-semibold text-emerald-600">{d.eligible_count}</td>
                  <td className="px-4 py-3 font-medium">{d.registration_count}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {d.registration_deadline ? new Date(d.registration_deadline).toLocaleDateString() : "TBD"}
                  </td>
                  <td className="px-4 py-3">
                    <span className="px-2 py-0.5 rounded-full text-xs font-medium capitalize bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                      {d.workflow_status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <button onClick={() => openDetails(d.id)} className="text-xs text-indigo-600 font-medium hover:underline">
                      Details
                    </button>
                    <button onClick={() => handleRecalculate(d.id)} className="text-xs text-slate-600 hover:underline">
                      Recalculate
                    </button>
                    <a
                      href={`/api/recruitment/${d.id}/export`}
                      className="text-xs text-emerald-600 font-medium hover:underline"
                    >
                      CSV
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {drives.map((d) => (
            <div
              key={d.id}
              className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <span className="w-10 h-10 rounded-xl bg-indigo-600 text-white font-bold text-sm flex items-center justify-center">
                      {d.company_initials}
                    </span>
                    <div>
                      <h3 className="font-bold text-slate-900 dark:text-white">{d.company_name}</h3>
                      <p className="text-xs text-slate-500">{d.job_role}</p>
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 capitalize">
                    {d.workflow_status.replace("_", " ")}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 mt-4 p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-xs">
                  <div>
                    <span className="text-slate-400 block">Package</span>
                    <span className="font-semibold">{d.salary_package || "TBD"}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Eligible</span>
                    <span className="font-semibold text-emerald-600">{d.eligible_count}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Registered</span>
                    <span className="font-semibold">{d.registration_count}</span>
                  </div>
                </div>
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-slate-800 text-xs">
                <button onClick={() => openDetails(d.id)} className="font-semibold text-indigo-600 hover:underline">
                  View Details
                </button>
                <div className="flex items-center gap-3">
                  <button onClick={() => navigate(`/registrations?drive_id=${d.id}`)} className="text-slate-600 hover:underline">
                    Form
                  </button>
                  <button onClick={() => navigate(`/eligibility?drive_id=${d.id}`)} className="text-slate-600 hover:underline">
                    Eligibility
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Drive Detail Drawer/Modal */}
      {selectedDrive && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 max-w-2xl w-full p-6 space-y-4 max-h-[85vh] overflow-y-auto custom-scrollbar">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                  {selectedDrive.company_name} — {selectedDrive.job_role}
                </h3>
                <p className="text-xs text-slate-500">
                  Min CGPA: {selectedDrive.min_cgpa ?? "None"} • Max Backlogs: {selectedDrive.max_active_backlogs ?? "Any"} • Mode: {selectedDrive.execution_mode}
                </p>
              </div>
              <button onClick={() => setSelectedDrive(null)} className="text-sm text-slate-400 hover:text-slate-700">
                Close
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => handleRecalculate(selectedDrive.id)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Recalculate Eligibility
              </button>
              <a
                href={`/api/recruitment/${selectedDrive.id}/export`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-700 text-xs font-semibold"
              >
                <Download className="w-3.5 h-3.5" /> Export Eligible CSV
              </a>
              {selectedDrive.sandbox_sheet_path && (
                <a
                  href={selectedDrive.sandbox_sheet_path}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-50 text-blue-700 text-xs font-semibold"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5" /> Download Sandbox Excel
                </a>
              )}
              <button
                onClick={() => handleArchive(selectedDrive.id)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-xs font-semibold"
              >
                <Archive className="w-3.5 h-3.5" /> Archive Drive
              </button>
            </div>

            <div className="flex flex-wrap gap-3 text-sm font-semibold text-indigo-600">
              {selectedDrive.google_sheet_url && (
                <a href={selectedDrive.google_sheet_url} target="_blank" rel="noreferrer">Open Google Sheet</a>
              )}
              {selectedDrive.registration_form_url?.startsWith("https://") && (
                <a href={selectedDrive.registration_form_url} target="_blank" rel="noreferrer">Open registration form</a>
              )}
              {selectedDrive.google_form_id && !selectedDrive.form_access_confirmed && (
                <button onClick={async () => {
                  try {
                    await api.post(`/recruitment/${selectedDrive.id}/confirm-form-access`);
                    toast.success("Responder access recorded.");
                    setSelectedDrive({ ...selectedDrive, form_access_confirmed: true });
                  } catch (error: any) {
                    toast.error(error.response?.data?.detail || "Could not record responder access.");
                  }
                }}>I verified responder access</button>
              )}
            </div>

            {selectedDrive.change_history?.length > 0 && (
              <div className="border-t border-slate-200 dark:border-slate-800 pt-3 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-600">
                  <GitCompare className="w-4 h-4" /> Automatic Requirement Change History
                </div>
                {selectedDrive.change_history.map((ch: any) => (
                  <div key={ch.id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-xs space-y-1">
                    <div className="font-semibold">{ch.summary}</div>
                    <div className="text-slate-500">
                      {ch.field_changes.map((fc: any, idx: number) => (
                        <span key={idx} className="mr-3">
                          {fc.field}: <strong>{String(fc.old_value)}</strong> → <strong>{String(fc.new_value)}</strong>
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Create Drive Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <form
            onSubmit={handleCreate}
            className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 max-w-md w-full p-6 space-y-3"
          >
            <h3 className="text-base font-bold">Create Recruitment Drive</h3>
            <input required placeholder="Company Name" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <input required placeholder="Job Role" value={form.job_role} onChange={(e) => setForm({ ...form, job_role: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <input placeholder="Salary Package (e.g., 10 LPA)" value={form.salary_package} onChange={(e) => setForm({ ...form, salary_package: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <div className="grid grid-cols-2 gap-2">
              <input placeholder="Min CGPA" value={form.min_cgpa} onChange={(e) => setForm({ ...form, min_cgpa: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
              <input placeholder="Max Backlogs" value={form.max_active_backlogs} onChange={(e) => setForm({ ...form, max_active_backlogs: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            </div>
            <input placeholder="Departments (comma-separated)" value={form.eligible_departments} onChange={(e) => setForm({ ...form, eligible_departments: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 text-sm text-slate-500">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium">Create & Evaluate</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
