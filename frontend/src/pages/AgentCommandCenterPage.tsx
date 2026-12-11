import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Clock,
  Download,
  Loader2,
  PauseCircle,
  Play,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";
import { useAppContext } from "../context/AppContext";

export const AgentCommandCenterPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialRunId = searchParams.get("run_id");

  const [emails, setEmails] = useState<any[]>([]);
  const [selectedEmailId, setSelectedEmailId] = useState<number | "">("");
  const [workflow, setWorkflow] = useState<any>(null);
  const [running, setRunning] = useState(false);
  const [approvalCgpa, setApprovalCgpa] = useState<string>("");
  const { settings, agentStatus, updateSettings, refreshAppState } = useAppContext();

  const loadData = async (runId?: string | number | null) => {
    try {
      const [emailRes, statusRes] = await Promise.all([
        api.get("/emails"),
        runId ? api.get(`/workflows/${runId}`) : api.get("/agent/status"),
      ]);
      const recruitEmails = emailRes.data.items.filter((email: any) =>
        email.is_recruitment && (settings?.execution_mode !== "live" || email.source === "gmail"));

      setEmails(recruitEmails);
      if (!selectedEmailId && recruitEmails.length > 0) {
        const unproc = recruitEmails.find((e: any) => e.processed_status === "unprocessed") || recruitEmails[0];
        setSelectedEmailId(unproc.id);
      }
      if (runId) {
        setWorkflow(statusRes.data);
      } else if (statusRes.data.current_workflow) {
        setWorkflow(statusRes.data.current_workflow);
      }
    } catch {
      // ignore initial errors
    }
  };

  useEffect(() => {
    loadData(initialRunId);
  }, [initialRunId, settings?.execution_mode]);

  useEffect(() => {
    if (!initialRunId && agentStatus?.current_workflow && agentStatus.current_workflow.id !== workflow?.id) {
      setWorkflow(agentStatus.current_workflow);
    }
  }, [agentStatus?.current_workflow?.id, initialRunId]);

  // Poll while workflow is running
  useEffect(() => {
    if (!workflow || !["running", "pending"].includes(workflow.status)) return;
    const id = setInterval(async () => {
      const res = await api.get(`/workflows/${workflow.id}`);
      setWorkflow(res.data);
      if (!["running", "pending"].includes(res.data.status)) {
        refreshAppState();
      }
    }, 600);
    return () => clearInterval(id);
  }, [workflow?.id, workflow?.status]);

  const syncGmail = async () => {
    try {
      const { data } = await api.post("/emails/sync");
      toast.success(`Gmail sync complete. ${data.added} new email(s).`);
      await Promise.all([loadData(workflow?.id), refreshAppState()]);
    } catch (error: any) {
      toast.error(error.response?.data?.detail || "Gmail sync failed.");
    }
  };

  const handleStartAgent = async (isDemo = false) => {
    setRunning(true);
    try {
      const res = await api.post("/agent/run?background=true", {
        email_id: isDemo ? undefined : selectedEmailId || undefined,
        is_demo: isDemo,
        execution_mode: settings?.execution_mode || "sandbox",
        autopilot: isDemo ? true : settings?.autopilot_enabled,
      });
      setWorkflow(res.data);
      toast.success(`Agent workflow #${res.data.id} launched`);
      // Fetch updated state right away
      setTimeout(async () => {
        const w = await api.get(`/workflows/${res.data.id}`);
        setWorkflow(w.data);
        refreshAppState();
      }, 500);
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Failed to start agent");
    } finally {
      setRunning(false);
    }
  };

  const handleApprove = async () => {
    if (!workflow) return;
    try {
      const updatedReq = approvalCgpa ? { min_cgpa: parseFloat(approvalCgpa) } : undefined;
      const res = await api.post("/agent/approve", {
        workflow_run_id: workflow.id,
        updated_requirements: updatedReq,
      });
      setWorkflow(res.data);
      toast.success("Action approved and workflow resumed!");
      refreshAppState();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Approval failed");
    }
  };

  const handleReject = async () => {
    if (!workflow) return;
    try {
      const res = await api.post("/agent/reject", {
        workflow_run_id: workflow.id,
        reason: "Coordinator rejected workflow execution",
      });
      setWorkflow(res.data);
      toast("Workflow rejected", { icon: "🛑" });
      refreshAppState();
    } catch (err: any) {
      toast.error("Reject failed");
    }
  };

  const handleRetry = async () => {
    if (!workflow) return;
    try {
      const res = await api.post(`/workflows/${workflow.id}/retry`);
      setWorkflow(res.data);
      toast.success("Retried failed step");
      refreshAppState();
    } catch (err: any) {
      toast.error("Retry failed");
    }
  };

  const stepStyle = (status: string) => {
    switch (status) {
      case "completed":
        return "border-emerald-500/60 bg-emerald-50/70 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-200";
      case "running":
        return "border-blue-500 bg-blue-50 dark:bg-blue-950/40 text-blue-800 dark:text-blue-200 ring-2 ring-blue-400/40";
      case "failed":
        return "border-red-500 bg-red-50 dark:bg-red-950/40 text-red-800 dark:text-red-200";
      case "requires_approval":
        return "border-amber-500 bg-amber-50 dark:bg-amber-950/40 text-amber-800 dark:text-amber-200 ring-2 ring-amber-400/40";
      case "skipped":
        return "border-slate-300 dark:border-slate-700 bg-slate-100/60 dark:bg-slate-800/40 text-slate-400";
      default:
        return "border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400";
    }
  };

  const stepIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />;
      case "running":
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin shrink-0" />;
      case "failed":
        return <XCircle className="w-4 h-4 text-red-500 shrink-0" />;
      case "requires_approval":
        return <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />;
      default:
        return <Clock className="w-4 h-4 text-slate-400 shrink-0" />;
    }
  };

  const activeStep = workflow?.steps?.find((s: any) => s.status === "running" || s.status === "requires_approval");

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold">Gmail monitoring</h2>
            <p className="mt-1 text-xs text-slate-500">
              {agentStatus?.gmail_monitoring ? "Polling" : "Inactive"} ? {agentStatus?.gmail_account || "No Google account"} ? {agentStatus?.gmail_detected_count ?? 0} candidates
            </p>
          </div>
          <button onClick={syncGmail} className="rounded-lg border px-3 py-2 text-xs font-semibold">Sync Gmail Now</button>
        </div>
        {agentStatus?.gmail_last_sync && <p className="mt-2 text-xs text-slate-500">Last sync {new Date(agentStatus.gmail_last_sync).toLocaleString()}</p>}
        {agentStatus?.gmail_next_sync && <p className="text-xs text-slate-500">Next sync {new Date(agentStatus.gmail_next_sync).toLocaleString()}</p>}
        {agentStatus?.gmail_sync_error && <p role="alert" className="mt-2 text-xs text-red-600">{agentStatus.gmail_sync_error}</p>}
      </section>
      {/* Command Header */}
      <div className="bg-gradient-to-r from-[#0B162C] to-[#1B3358] text-white rounded-xl p-6 shadow-md">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div className="p-3 rounded-xl bg-indigo-500/20 border border-indigo-400/30">
              <Bot className="w-7 h-7 text-indigo-300" />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-xl font-bold">Live AI Agent Command Center</h1>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">
                  {settings?.pause_future_processing ? "PAUSED" : "ONLINE"}
                </span>
              </div>
              <p className="text-sm text-slate-300 mt-1">
                Deterministic 17-state autonomous recruitment orchestrator with real-time execution graph & approval gates.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={selectedEmailId}
              onChange={(e) => setSelectedEmailId(Number(e.target.value))}
              className="px-3 py-2 rounded-lg bg-slate-900/80 border border-slate-700 text-sm text-white max-w-xs"
            >
              {emails.map((e) => (
                <option key={e.id} value={e.id}>
                  [{e.processed_status}] {e.subject.slice(0, 48)}
                </option>
              ))}
            </select>

            <button
              onClick={() => handleStartAgent(false)}
              disabled={running}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-500 hover:bg-indigo-600 text-white text-sm font-semibold transition-colors"
            >
              <Play className="w-4 h-4" />
              Start Agent
            </button>

            <button
              onClick={() =>
                updateSettings({ pause_future_processing: !settings?.pause_future_processing })
              }
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700"
            >
              <PauseCircle className="w-4 h-4" />
              {settings?.pause_future_processing ? "Resume Agent" : "Pause Future"}
            </button>
          </div>
        </div>

        {/* Live Progress Strip */}
        {workflow && (
          <div className="mt-6 pt-5 border-t border-slate-700/70 grid grid-cols-2 md:grid-cols-5 gap-4 text-xs">
            <div>
              <div className="text-slate-400">Current Workflow</div>
              <div className="font-semibold text-white mt-0.5">
                #{workflow.id} — {workflow.company_name || workflow.email_subject?.slice(0, 28) || "Processing"}
              </div>
            </div>
            <div>
              <div className="text-slate-400">Status & Mode</div>
              <div className="font-semibold text-indigo-300 mt-0.5 uppercase">
                {workflow.status.replace("_", " ")} ({workflow.execution_mode})
              </div>
            </div>
            <div>
              <div className="text-slate-400">Active Tool</div>
              <div className="font-mono text-emerald-300 mt-0.5">
                {activeStep ? activeStep.tool_name : workflow.status === "completed" ? "ReportBuilder" : "Idle"}
              </div>
            </div>
            <div>
              <div className="text-slate-400">Measured Duration</div>
              <div className="font-semibold text-white mt-0.5">
                {workflow.duration_seconds ? `${workflow.duration_seconds}s` : "In progress..."}
              </div>
            </div>
            <div>
              <div className="text-slate-400">Progress ({workflow.progress_percentage}%)</div>
              <div className="w-full h-2 bg-slate-800 rounded-full mt-1.5 overflow-hidden">
                <div
                  className="h-full bg-emerald-400 transition-all duration-300"
                  style={{ width: `${workflow.progress_percentage}%` }}
                />
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Approval Gate Banner if Waiting Approval */}
      {workflow?.status === "waiting_approval" && (
        <div className="bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-700 rounded-xl p-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-amber-800 dark:text-amber-300 font-semibold text-sm">
              <AlertTriangle className="w-5 h-5" />
              Coordinator Approval Required Before External Execution
            </div>
            <p className="text-sm text-amber-700 dark:text-amber-200">{workflow.decision_summary}</p>
            {workflow.action_plan?.length > 0 && (
              <ul className="text-xs text-amber-800/80 dark:text-amber-300/80 list-disc pl-5 pt-1">
                {workflow.action_plan.map((item: string, idx: number) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <input
              type="number"
              step="0.1"
              placeholder="Override Min CGPA (optional)"
              value={approvalCgpa}
              onChange={(e) => setApprovalCgpa(e.target.value)}
              className="px-3 py-2 rounded-lg border border-amber-300 bg-white dark:bg-slate-900 text-xs w-48"
            />
            <button
              onClick={handleApprove}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold"
            >
              <ShieldCheck className="w-4 h-4" />
              Approve Action
            </button>
            <button
              onClick={handleReject}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white text-sm font-semibold"
            >
              <XCircle className="w-4 h-4" />
              Reject Action
            </button>
          </div>
        </div>
      )}

      {/* Failed Banner with Retry */}
      {["failed", "partially_completed"].includes(workflow?.status) && (
        <div className="bg-red-50 dark:bg-red-950/40 border border-red-300 dark:border-red-700 rounded-xl p-4 flex items-center justify-between">
          <div className="text-sm text-red-700 dark:text-red-300 font-medium">{workflow.error_message}</div>
          <button
            onClick={handleRetry}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Retry Failed Step
          </button>
        </div>
      )}

      {/* Node-based 17-Stage Visual Workflow Graph */}
      {workflow ? (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <div className="xl:col-span-2 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Connected Agent Execution Graph (17 States)
              </h2>
              {["completed", "partially_completed", "failed", "cancelled"].includes(workflow.status) && (
                <a
                  href={`/api/workflows/${workflow.id}/report`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 text-xs font-semibold hover:bg-indigo-100"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download Execution Report
                </a>
              )}
            </div>

            <div className="mb-4 flex flex-wrap gap-3 text-xs font-semibold text-indigo-600">
              {workflow.steps.map((step: any) => {
                const output = step.output_payload || {};
                const links = [
                  ["Open Google Sheet", output.spreadsheet_url],
                  ["Open Calendar Event", output.calendar_url],
                  ["Open deadline event", output.deadline_calendar_url],
                  ["Open registration form", output.registration_form_url],
                ].filter(([, url]) => typeof url === "string" && url.startsWith("https://"));
                return links.map(([label, url]) => <a key={`${step.id}-${label}`} href={url} target="_blank" rel="noreferrer">{label}</a>);
              })}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {workflow.steps.map((step: any) => (
                <motion.div
                  key={step.id}
                  initial={{ opacity: 0.7, scale: 0.98 }}
                  animate={{ opacity: 1, scale: 1 }}
                  className={`p-3.5 rounded-xl border transition-all ${stepStyle(step.status)}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-bold opacity-70">#{step.step_order}</span>
                      <span className="text-xs font-semibold leading-snug">{step.label}</span>
                    </div>
                    {stepIcon(step.status)}
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px] opacity-80">
                    <span className="font-mono">{step.tool_name}</span>
                    <span>{step.duration_ms ? `${step.duration_ms}ms` : step.status}</span>
                  </div>
                </motion.div>
              ))}
            </div>
          </div>

          {/* Step-by-Step Decision Explanations & Execution Report */}
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm flex flex-col max-h-[680px]">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
              Agent Decision Explanations
            </h2>
            <div className="flex-1 overflow-y-auto custom-scrollbar space-y-3 pr-1">
              {workflow.steps
                .filter((s: any) => s.decision_explanation || s.error_details)
                .map((s: any) => (
                  <div
                    key={s.id}
                    className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-700/60 text-xs"
                  >
                    <div className="flex items-center justify-between font-semibold text-slate-800 dark:text-slate-200">
                      <span>
                        {s.step_order}. {s.label}
                      </span>
                      <span className="uppercase text-[10px] text-indigo-600 dark:text-indigo-400">{s.status}</span>
                    </div>
                    <p className="text-slate-600 dark:text-slate-300 mt-1">
                      {s.error_details || s.decision_explanation}
                    </p>
                  </div>
                ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-12 text-center">
          <Bot className="w-10 h-10 text-indigo-500 mx-auto mb-3" />
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">No workflow active yet</h3>
          <p className="text-sm text-slate-500 mt-1">
            Select a recruitment email above and click <strong>Start Agent</strong> or click <strong>Run Sandbox Demo</strong> in the top bar.
          </p>
        </div>
      )}
    </div>
  );
};
