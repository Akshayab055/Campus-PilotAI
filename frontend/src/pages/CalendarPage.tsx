import React, { useEffect, useState } from "react";
import { AlertTriangle, Calendar as CalIcon, CheckCircle2, Download, Plus } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const CalendarPage: React.FC = () => {
  const [events, setEvents] = useState<any[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    title: "",
    event_type: "assessment",
    start_time: "",
    end_time: "",
    location: "Seminar Hall A",
  });

  const loadEvents = async () => {
    const res = await api.get("/calendar");
    setEvents(res.data.items);
  };

  useEffect(() => {
    loadEvents();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post("/calendar", {
        ...form,
        start_time: new Date(form.start_time).toISOString(),
        end_time: new Date(form.end_time).toISOString(),
      });
      if (res.data.has_conflict) {
        toast("Conflict detected! Review alternatives below.", { icon: "⚠️" });
      } else {
        toast.success("Calendar event scheduled");
      }
      setShowCreate(false);
      loadEvents();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to schedule event");
    }
  };

  const handleReschedule = async (eventId: number, slot: { start_time: string; end_time: string }) => {
    await api.post(`/calendar/${eventId}/resolve`, null, {
      params: { new_start_time: slot.start_time, new_end_time: slot.end_time },
    });
    toast.success("Event rescheduled to conflict-free slot");
    loadEvents();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <CalIcon className="w-5 h-5 text-indigo-600" />
            Recruitment Calendar & Conflict Detection
          </h1>
          <p className="text-sm text-slate-500">
            Tracks drives, deadlines, assessments, and overlaps with ICS downloads & Google Calendar sync.
          </p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium"
        >
          <Plus className="w-4 h-4" /> Schedule Event
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {events.map((ev) => (
          <div
            key={ev.id}
            className={`bg-white dark:bg-slate-900 rounded-xl border p-5 shadow-sm space-y-3 ${
              ev.has_conflict && ev.approval_status === "pending_approval"
                ? "border-amber-400 dark:border-amber-600"
                : "border-slate-200 dark:border-slate-800"
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="text-[11px] font-semibold uppercase tracking-wide text-indigo-600">
                  {ev.event_type.replace("_", " ")}
                </span>
                <h3 className="font-bold text-slate-900 dark:text-white">{ev.title}</h3>
                <p className="text-xs text-slate-500 mt-1">
                  {new Date(ev.start_time).toLocaleString()} — {new Date(ev.end_time).toLocaleTimeString()}
                </p>
                <p className="text-xs text-slate-400">{ev.location}</p>
              </div>
              <a
                href={ev.ics_file_path || `/api/calendar/${ev.id}/ics`}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-medium hover:bg-slate-200"
              >
                <Download className="w-3.5 h-3.5" /> .ICS
              </a>
            </div>

            {ev.has_conflict && ev.approval_status === "pending_approval" && (
              <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs space-y-2">
                <div className="flex items-center gap-1.5 font-semibold text-amber-800 dark:text-amber-300">
                  <AlertTriangle className="w-4 h-4" />
                  Overlap Detected ({ev.conflict_details?.affected_student_count || 0} shared eligible students)
                </div>
                {ev.conflict_details?.suggested_alternatives?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {ev.conflict_details.suggested_alternatives.map((alt: any, idx: number) => (
                      <button
                        key={idx}
                        onClick={() => handleReschedule(ev.id, alt)}
                        className="px-2 py-1 rounded bg-white dark:bg-slate-900 border border-amber-300 text-amber-800 dark:text-amber-200 hover:bg-amber-100"
                      >
                        Move to {alt.label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {!ev.has_conflict && (
              <div className="flex items-center gap-1.5 text-xs text-emerald-600">
                <CheckCircle2 className="w-3.5 h-3.5" /> No scheduling conflict • Source: {ev.source}
              </div>
            )}
          </div>
        ))}
      </div>

      {showCreate && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <form onSubmit={handleCreate} className="bg-white dark:bg-slate-900 rounded-xl border max-w-md w-full p-6 space-y-3">
            <h3 className="text-base font-bold">Schedule Placement Event</h3>
            <input required placeholder="Event Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <select value={form.event_type} onChange={(e) => setForm({ ...form, event_type: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent">
              <option value="recruitment_drive">Recruitment Drive</option>
              <option value="assessment">Assessment</option>
              <option value="interview">Interview</option>
              <option value="registration_deadline">Registration Deadline</option>
            </select>
            <input required type="datetime-local" value={form.start_time} onChange={(e) => setForm({ ...form, start_time: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <input required type="datetime-local" value={form.end_time} onChange={(e) => setForm({ ...form, end_time: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <input placeholder="Location" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} className="w-full px-3 py-2 rounded-lg border text-sm bg-transparent" />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 text-sm text-slate-500">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium">Schedule</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
