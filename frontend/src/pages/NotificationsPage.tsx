import React, { useEffect, useState } from "react";
import { Bell, MailCheck, RefreshCw, Send } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const NotificationsPage: React.FC = () => {
  const [notifications, setNotifications] = useState<any[]>([]);
  const [drives, setDrives] = useState<any[]>([]);
  const [driveId, setDriveId] = useState("");
  const [preview, setPreview] = useState<any>(null);

  const loadData = async () => {
    const [nRes, dRes] = await Promise.all([api.get("/notifications"), api.get("/recruitment")]);
    setNotifications(nRes.data.items);
    setDrives(dRes.data.items);
    if (!driveId && dRes.data.items.length > 0) setDriveId(String(dRes.data.items[0].id));
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleDispatch = async (type: "invitation" | "reminder") => {
    if (!driveId) return;
    try {
      const { data } = await api.post("/notifications", { drive_id: Number(driveId), notification_type: type });
      if (data.failed_count) toast.error(`${data.failed_count} Gmail send result(s) unconfirmed. Check the notification log.`);
      else if (data.sent_count) toast.success(`${data.sent_count} notification(s) accepted or queued. See channel in the log.`);
      else toast("No new authorized recipients for this drive.");
      await loadData();
    } catch (error: any) {
      toast.error(error.response?.data?.detail || "Could not dispatch notifications.");
    }
  };

  const handleRetry = async (id: number) => {
    await api.post(`/notifications/${id}/retry`);
    toast.success("Retried notification");
    loadData();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Bell className="w-5 h-5 text-indigo-600" />
            Notification Outbox & Gmail History
          </h1>
          <p className="text-sm text-slate-500">
            Personalized student outreach with strict deduplication, safe-domain checks, and deadline reminder guards.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={driveId}
            onChange={(e) => setDriveId(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            {drives.map((d) => (
              <option key={d.id} value={d.id}>{d.company_name}</option>
            ))}
          </select>
          <button
            onClick={() => handleDispatch("invitation")}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium"
          >
            <Send className="w-4 h-4" /> Send Invitations
          </button>
          <button
            onClick={() => handleDispatch("reminder")}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm font-medium"
          >
            <MailCheck className="w-4 h-4" /> Send Reminders
          </button>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-x-auto shadow-sm">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
            <tr>
              <th className="px-4 py-3 font-medium">Recipient</th>
              <th className="px-4 py-3 font-medium">Type</th>
              <th className="px-4 py-3 font-medium">Channel</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {notifications.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                  No notifications generated yet. Run a workflow or send invitations above.
                </td>
              </tr>
            ) : (
              notifications.map((n) => (
                <tr key={n.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900 dark:text-white">{n.recipient_name}</div>
                    <div className="text-xs text-slate-400">{n.recipient_email}</div>
                  </td>
                  <td className="px-4 py-3 capitalize text-xs">{n.notification_type.replace("_", " ")}</td>
                  <td className="px-4 py-3 text-xs font-mono">
                    {n.channel === "gmail" ? "Gmail API" : "Sandbox Outbox"}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                      n.status === "sent"
                        ? "bg-emerald-50 text-emerald-700"
                        : n.status === "failed"
                        ? "bg-red-50 text-red-700"
                        : "bg-amber-50 text-amber-700"
                    }`}>
                      {n.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <button onClick={() => setPreview(n)} className="text-xs text-indigo-600 font-medium hover:underline">
                      Preview
                    </button>
                    {n.status === "failed" && n.channel !== "gmail" && (
                      <button onClick={() => handleRetry(n.id)} className="text-xs text-red-600 inline-flex items-center gap-1">
                        <RefreshCw className="w-3 h-3" /> Retry
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {preview && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-white dark:bg-slate-900 rounded-xl border max-w-lg w-full p-6 space-y-3">
            <div className="flex justify-between items-center">
              <h3 className="font-bold text-sm">{preview.subject}</h3>
              <button onClick={() => setPreview(null)} className="text-xs text-slate-400">Close</button>
            </div>
            <div className="text-xs text-slate-500">To: {preview.recipient_name} ({preview.recipient_email})</div>
            <pre className="whitespace-pre-wrap font-sans text-xs bg-slate-50 dark:bg-slate-950 p-4 rounded-lg border">
              {preview.body}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
};
