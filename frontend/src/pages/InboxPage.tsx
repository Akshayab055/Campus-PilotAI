import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Bot,
  CheckCircle2,
  Mail,
  Plus,
  RefreshCw,
  Search,
  Shield,
  Sparkles,
} from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const InboxPage: React.FC = () => {
  const [emails, setEmails] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [showCompose, setShowCompose] = useState(false);
  const [composeForm, setComposeForm] = useState({ sender: "", subject: "", body: "" });
  const [processing, setProcessing] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const navigate = useNavigate();

  const fetchEmails = async () => {
    const res = await api.get("/emails", { params: { status: statusFilter, search } });
    setEmails(res.data.items);
    if (res.data.items.length > 0 && !selected) {
      setSelected(res.data.items[0]);
    } else if (selected) {
      const updated = res.data.items.find((i: any) => i.id === selected.id);
      if (updated) setSelected(updated);
    }
  };

  useEffect(() => {
    fetchEmails();
  }, [statusFilter, search]);

  const handleSyncGmail = async () => {
    setSyncing(true);
    try {
      const res = await api.post("/emails/sync");
      toast.success(`Synced Gmail: ${res.data.added} new, ${res.data.skipped_duplicates} deduplicated`);
      fetchEmails();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Gmail not connected. Configure OAuth in Integrations.");
    } finally {
      setSyncing(false);
    }
  };

  const handleComposeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post("/emails", { ...composeForm, source: "manual" });
      if (res.data.duplicate) {
        toast("Duplicate email prevented!", { icon: "🛡️" });
      } else {
        toast.success("Email added to Recruitment Inbox");
      }
      setShowCompose(false);
      setComposeForm({ sender: "", subject: "", body: "" });
      await fetchEmails();
      setSelected(res.data.email);
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to add email");
    }
  };

  const handleExtractPreview = async (runAgent = false) => {
    if (!selected) return;
    setProcessing(true);
    try {
      const res = await api.post("/emails/process", {
        email_id: selected.id,
        run_agent: runAgent,
      });
      setSelected(res.data.email);
      await fetchEmails();
      if (runAgent && res.data.workflow_run) {
        toast.success("AI Agent workflow launched!");
        navigate(`/agent?run_id=${res.data.workflow_run.id}`);
      } else {
        toast.success(`Extracted via ${res.data.extracted.extraction_source}`);
      }
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Extraction failed");
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Recruitment Inbox</h1>
          <p className="text-sm text-slate-500">
            Gmail-synced & sample recruitment announcements with untrusted-input sanitization and AI extraction.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={handleSyncGmail}
            disabled={syncing}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <RefreshCw className={`w-4 h-4 ${syncing ? "animate-spin" : ""}`} />
            Sync Gmail
          </button>
          <button
            onClick={() => setShowCompose(true)}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
          >
            <Plus className="w-4 h-4" />
            Manual Email Input
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search sender, subject, or keywords..."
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
          <option value="ALL">All Statuses</option>
          <option value="unprocessed">Unprocessed</option>
          <option value="processed">Processed</option>
          <option value="requires_review">Requires Review</option>
        </select>
      </div>

      {/* Split Pane */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 divide-y divide-slate-100 dark:divide-slate-800 max-h-[680px] overflow-y-auto custom-scrollbar">
          {emails.map((e) => (
            <button
              key={e.id}
              onClick={() => setSelected(e)}
              className={`w-full text-left p-4 transition-colors ${
                selected?.id === e.id
                  ? "bg-indigo-50/70 dark:bg-indigo-950/30 border-l-4 border-indigo-600"
                  : "hover:bg-slate-50 dark:hover:bg-slate-800/40"
              }`}
            >
              <div className="flex items-center justify-between gap-2 text-xs text-slate-500">
                <span className="font-medium truncate">{e.sender}</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-semibold capitalize shrink-0 ${
                    e.processed_status === "processed"
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                      : e.processed_status === "requires_review"
                      ? "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  {e.processed_status.replace("_", " ")}
                </span>
              </div>
              <div className="font-semibold text-sm text-slate-900 dark:text-white mt-1 line-clamp-1">
                {e.subject}
              </div>
              <div className="flex items-center gap-2 mt-1.5 text-[11px] text-slate-400">
                <span>{e.is_recruitment ? "Recruitment" : "Non-Recruitment"}</span>
                {e.is_update_email && <span className="text-indigo-500 font-semibold">• Update Notice</span>}
                <span>• {e.source}</span>
              </div>
            </button>
          ))}
        </div>

        {/* Email Viewer & Extraction Preview */}
        <div className="lg:col-span-7 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 flex flex-col gap-4">
          {selected ? (
            <>
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-white">{selected.subject}</h2>
                  <div className="text-xs text-slate-500 mt-1">
                    From: <span className="font-medium text-slate-700 dark:text-slate-300">{selected.sender}</span> •{" "}
                    {new Date(selected.received_at).toLocaleString()}
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => handleExtractPreview(false)}
                    disabled={processing}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-indigo-200 dark:border-indigo-800 bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 text-xs font-semibold"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    Extract Preview
                  </button>
                  <button
                    onClick={() => handleExtractPreview(true)}
                    disabled={processing}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                  >
                    <Bot className="w-3.5 h-3.5" />
                    Process with AI Agent
                  </button>
                </div>
              </div>

              <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800/60 text-xs text-slate-500">
                <Shield className="w-4 h-4 text-emerald-500 shrink-0" />
                Email body is treated strictly as untrusted data. Embedded instructions cannot authorize external actions.
              </div>

              <pre className="whitespace-pre-wrap font-sans text-sm text-slate-700 dark:text-slate-300 bg-slate-50 dark:bg-slate-950/60 p-4 rounded-lg border border-slate-200 dark:border-slate-800 max-h-64 overflow-y-auto custom-scrollbar">
                {selected.body}
              </pre>

              {selected.extracted_data && (
                <div className="rounded-xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/40 dark:bg-indigo-950/20 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs font-bold text-indigo-900 dark:text-indigo-200">
                      <CheckCircle2 className="w-4 h-4 text-indigo-600" />
                      Structured AI Extraction Preview
                    </div>
                    <span className="px-2 py-0.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-[11px] font-mono">
                      Source: {selected.extraction_source}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                    <div>
                      <span className="text-slate-400 block">Company</span>
                      <span className="font-semibold">{selected.extracted_data.company_name || "Missing"}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Role</span>
                      <span className="font-semibold">{selected.extracted_data.job_role || "Missing"}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Package</span>
                      <span className="font-semibold">{selected.extracted_data.salary_package || "Not specified"}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Min CGPA</span>
                      <span className="font-semibold">{selected.extracted_data.min_cgpa ?? "None"}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Max Backlogs</span>
                      <span className="font-semibold">{selected.extracted_data.max_active_backlogs ?? "Any"}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Departments</span>
                      <span className="font-semibold">
                        {(selected.extracted_data.eligible_departments || []).join(", ") || "All"}
                      </span>
                    </div>
                  </div>

                  {(selected.extracted_data.missing_information?.length > 0 ||
                    selected.extracted_data.ambiguity_reasons?.length > 0) && (
                    <div className="flex items-start gap-2 text-xs text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/50 p-2.5 rounded-lg">
                      <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                      <div>
                        <strong>Routed to Coordinator Review:</strong>{" "}
                        {[
                          ...(selected.extracted_data.missing_information || []),
                          ...(selected.extracted_data.ambiguity_reasons || []),
                        ].join("; ")}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </>
          ) : (
            <div className="py-16 text-center text-slate-400">
              <Mail className="w-10 h-10 mx-auto mb-2" />
              Select an email to inspect and process.
            </div>
          )}
        </div>
      </div>

      {/* Compose Modal */}
      {showCompose && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <form
            onSubmit={handleComposeSubmit}
            className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 max-w-lg w-full p-6 space-y-4 shadow-xl"
          >
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Paste Manual Recruitment Email</h3>
            <input
              required
              placeholder="Sender (e.g., hr@company.com)"
              value={composeForm.sender}
              onChange={(e) => setComposeForm({ ...composeForm, sender: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm"
            />
            <input
              required
              placeholder="Subject"
              value={composeForm.subject}
              onChange={(e) => setComposeForm({ ...composeForm, subject: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm"
            />
            <textarea
              required
              rows={6}
              placeholder="Paste unstructured recruitment announcement..."
              value={composeForm.body}
              onChange={(e) => setComposeForm({ ...composeForm, body: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCompose(false)}
                className="px-4 py-2 rounded-lg text-sm text-slate-600 hover:bg-slate-100"
              >
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium">
                Add to Inbox
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
