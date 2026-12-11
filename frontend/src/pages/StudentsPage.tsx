import React, { useEffect, useRef, useState } from "react";
import { Download, Eye, Plus, Search, Trash2, Upload } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

const DEPARTMENTS = ["ALL", "CSE", "IT", "AI&DS", "AI&ML", "ECE", "EEE", "Mechanical", "Civil"];

export const StudentsPage: React.FC = () => {
  const [students, setStudents] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [dept, setDept] = useState("ALL");
  const [placement, setPlacement] = useState("ALL");
  const [minCgpa, setMinCgpa] = useState("");
  const [profile, setProfile] = useState<any>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    reg_number: "",
    name: "",
    email: "",
    department: "CSE",
    graduation_year: 2027,
    cgpa: "8.0",
    active_backlogs: 0,
    skills: "Python, SQL",
  });
  const fileRef = useRef<HTMLInputElement>(null);

  const loadStudents = async () => {
    const res = await api.get("/students", {
      params: {
        page,
        page_size: 15,
        search: search || undefined,
        department: dept,
        placement_status: placement,
        min_cgpa: minCgpa ? parseFloat(minCgpa) : undefined,
      },
    });
    setStudents(res.data.items);
    setTotal(res.data.total);
  };

  useEffect(() => {
    loadStudents();
  }, [page, search, dept, placement, minCgpa]);

  const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.post("/students/import", fd);
      toast.success(`Imported ${res.data.imported}, Updated ${res.data.updated}`);
      loadStudents();
    } catch {
      toast.error("CSV import failed");
    }
  };

  const handleDelete = async (id: number, name: string) => {
    if (!window.confirm(`Delete student record for ${name}?`)) return;
    await api.delete(`/students/${id}`);
    toast.success("Student deleted");
    loadStudents();
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/students", {
        ...form,
        cgpa: form.cgpa ? parseFloat(form.cgpa) : null,
        skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
      });
      toast.success("Student added");
      setShowAdd(false);
      loadStudents();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to add student");
    }
  };

  const openProfile = async (id: number) => {
    const res = await api.get(`/students/${id}`);
    setProfile(res.data);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Student Directory ({total})</h1>
          <p className="text-sm text-slate-500">
            Synthetic student database across 8 departments with academic metrics, skills, and CSV import/export.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input ref={fileRef} type="file" accept=".csv" className="hidden" onChange={handleImport} />
          <button
            onClick={() => fileRef.current?.click()}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm font-medium"
          >
            <Upload className="w-4 h-4" /> Import CSV
          </button>
          <a href="/api/students/sample" className="px-3 py-2 text-xs font-semibold text-indigo-600">
            Sample CSV
          </a>
          <a
            href="/api/students/export"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm font-medium"
          >
            <Download className="w-4 h-4" /> Export CSV
          </a>
          <button
            onClick={() => setShowAdd(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium"
          >
            <Plus className="w-4 h-4" /> Add Student
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            placeholder="Search name, reg #, email..."
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          />
        </div>
        <select value={dept} onChange={(e) => { setDept(e.target.value); setPage(1); }} className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
          {DEPARTMENTS.map((d) => <option key={d} value={d}>{d === "ALL" ? "All Departments" : d}</option>)}
        </select>
        <input
          type="number"
          step="0.1"
          placeholder="Minimum CGPA (e.g. 7.5)"
          value={minCgpa}
          onChange={(e) => { setMinCgpa(e.target.value); setPage(1); }}
          className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
        />
        <select value={placement} onChange={(e) => { setPlacement(e.target.value); setPage(1); }} className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
          <option value="ALL">All Placement Status</option>
          <option value="unplaced">Unplaced</option>
          <option value="placed">Placed</option>
          <option value="opted_out">Opted Out</option>
        </select>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-x-auto shadow-sm">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
            <tr>
              <th className="px-4 py-3 font-medium">Reg #</th>
              <th className="px-4 py-3 font-medium">Student</th>
              <th className="px-4 py-3 font-medium">Dept</th>
              <th className="px-4 py-3 font-medium">Batch</th>
              <th className="px-4 py-3 font-medium">CGPA</th>
              <th className="px-4 py-3 font-medium">Backlogs</th>
              <th className="px-4 py-3 font-medium">Placement</th>
              <th className="px-4 py-3 font-medium text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {students.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="px-4 py-3 font-mono text-xs">{s.reg_number}</td>
                <td className="px-4 py-3">
                  <div className="font-semibold text-slate-900 dark:text-white">{s.name}</div>
                  <div className="text-xs text-slate-400">{s.email}</div>
                </td>
                <td className="px-4 py-3">{s.department}</td>
                <td className="px-4 py-3">{s.graduation_year}</td>
                <td className="px-4 py-3 font-semibold">{s.cgpa !== null ? s.cgpa.toFixed(2) : <span className="text-amber-500 text-xs">Missing</span>}</td>
                <td className="px-4 py-3">{s.active_backlogs}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium capitalize ${
                    s.placement_status === "unplaced"
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                  }`}>
                    {s.placement_status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => openProfile(s.id)} className="text-indigo-600 hover:text-indigo-800" title="View profile">
                    <Eye className="w-4 h-4 inline" />
                  </button>
                  <button onClick={() => handleDelete(s.id, s.name)} className="text-red-500 hover:text-red-700" title="Delete student">
                    <Trash2 className="w-4 h-4 inline" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-slate-500">
        <span>Showing page {page} of {Math.max(1, Math.ceil(total / 15))} ({total} total records)</span>
        <div className="flex gap-2">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="px-3 py-1.5 rounded border disabled:opacity-40">Previous</button>
          <button disabled={page * 15 >= total} onClick={() => setPage(page + 1)} className="px-3 py-1.5 rounded border disabled:opacity-40">Next</button>
        </div>
      </div>

      {/* Profile Modal */}
      {profile && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 max-w-lg w-full p-6 space-y-4">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="text-lg font-bold">{profile.name}</h3>
                <p className="text-xs text-slate-500">{profile.reg_number} • {profile.department} • Batch {profile.graduation_year}</p>
              </div>
              <button onClick={() => setProfile(null)} className="text-xs text-slate-400">Close</button>
            </div>
            <div className="grid grid-cols-3 gap-3 text-xs bg-slate-50 dark:bg-slate-800/50 p-3 rounded-lg">
              <div><span className="text-slate-400 block">CGPA</span><strong>{profile.cgpa ?? "Missing"}</strong></div>
              <div><span className="text-slate-400 block">10th / 12th</span><strong>{profile.tenth_percentage ?? "-"}% / {profile.twelfth_percentage ?? "-"}%</strong></div>
              <div><span className="text-slate-400 block">Backlogs</span><strong>{profile.active_backlogs}</strong></div>
            </div>
            <div className="text-xs">
              <span className="font-semibold block mb-1">Technical Skills</span>
              <div className="flex flex-wrap gap-1.5">
                {profile.skills.map((sk: string) => (
                  <span key={sk} className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">{sk}</span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Add Student Modal */}
      {showAdd && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <form onSubmit={handleAdd} className="bg-white dark:bg-slate-900 rounded-xl border max-w-md w-full p-6 space-y-3">
            <h3 className="text-base font-bold">Add Synthetic Student</h3>
            <input required placeholder="Reg Number (e.g. 23CSE999)" value={form.reg_number} onChange={(e) => setForm({ ...form, reg_number: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <input required placeholder="Full Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <input required type="email" placeholder="Safe Test Email (@campus-demo.edu)" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <div className="grid grid-cols-2 gap-2">
              <select value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} className="px-3 py-2 rounded-lg border text-sm bg-transparent">
                {DEPARTMENTS.filter((d) => d !== "ALL").map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
              <input placeholder="CGPA" value={form.cgpa} onChange={(e) => setForm({ ...form, cgpa: e.target.value })} className="px-3 py-2 rounded-lg border text-sm bg-transparent" />
            </div>
            <input placeholder="Skills (comma-separated)" value={form.skills} onChange={(e) => setForm({ ...form, skills: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowAdd(false)} className="px-4 py-2 text-sm text-slate-500">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium">Save Student</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
