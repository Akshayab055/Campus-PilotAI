import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  Briefcase,
  Calendar,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Cpu,
  FileCheck2,
  Inbox,
  LayoutDashboard,
  Moon,
  Play,
  Plug,
  Settings,
  ShieldAlert,
  Sun,
  Users,
} from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";
import { useAppContext } from "../context/AppContext";
import { CampusPilotLogo } from "./Logo";

const NAV_GROUPS = [
  {
    label: "WORKSPACE",
    items: [
      { to: "/", label: "Overview", icon: LayoutDashboard },
      { to: "/agent", label: "AI Agent", icon: Bot },
      { to: "/inbox", label: "Recruitment Inbox", icon: Inbox },
      { to: "/drives", label: "Recruitment Drives", icon: Briefcase },
      { to: "/students", label: "Student Directory", icon: Users },
    ],
  },
  {
    label: "AUTOMATION",
    items: [
      { to: "/eligibility", label: "Eligibility Engine", icon: Cpu },
      { to: "/workflows", label: "Workflow Runs", icon: Activity },
      { to: "/registrations", label: "Registrations", icon: FileCheck2 },
      { to: "/calendar", label: "Calendar", icon: Calendar },
      { to: "/notifications", label: "Notifications", icon: Bell },
    ],
  },
  {
    label: "SYSTEM",
    items: [
      { to: "/analytics", label: "Analytics", icon: BarChart3 },
      { to: "/integrations", label: "Integrations", icon: Plug },
      { to: "/audit-logs", label: "Audit Logs", icon: ShieldAlert },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export const Layout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);
  const { theme, toggleTheme, settings, agentStatus, refreshAppState } = useAppContext();
  const navigate = useNavigate();

  const statusColor =
    agentStatus?.agent_status === "running"
      ? "bg-blue-400 animate-pulse"
      : agentStatus?.agent_status === "waiting_approval"
      ? "bg-amber-400"
      : agentStatus?.agent_status === "paused"
      ? "bg-slate-400"
      : "bg-emerald-400";

  const statusText =
    agentStatus?.agent_status === "running"
      ? "Agent Executing"
      : agentStatus?.agent_status === "waiting_approval"
      ? "Approval Needed"
      : agentStatus?.agent_status === "paused"
      ? "Agent Paused"
      : "Agent Online";

  const handleRunLiveDemo = async () => {
    setDemoLoading(true);
    try {
      const res = await api.post("/agent/run", {
        is_demo: true,
        execution_mode: "sandbox",
        autopilot: true,
      });
      toast.success(`Sandbox workflow #${res.data.id} started.`);
      await refreshAppState();
      navigate(`/agent?run_id=${res.data.id}`);
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Could not start sandbox demo");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 dark:bg-slate-950">
      {/* Navy-Blue Collapsible Sidebar */}
      <aside
        className={`${
          collapsed ? "w-20" : "w-64"
        } flex flex-col bg-[#0B162C] text-slate-200 transition-all duration-200 border-r border-slate-800 shrink-0`}
      >
        <div className="flex items-center justify-between h-16 px-4 border-b border-slate-800/80">
          <div className="flex items-center gap-3 overflow-hidden">
            <CampusPilotLogo className="w-8 h-8 shrink-0" />
            {!collapsed && (
              <div className="leading-tight">
                <div className="font-semibold text-white tracking-tight text-sm">CampusPilot AI</div>
                <div className="text-[11px] text-indigo-300">Autopilot Edition</div>
              </div>
            )}
          </div>
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 overflow-y-auto custom-scrollbar py-4 px-2.5 space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              {!collapsed && (
                <div className="px-3 mb-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
                  {group.label}
                </div>
              )}
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      className={({ isActive }) =>
                        `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                          isActive
                            ? "bg-indigo-600 text-white shadow-sm"
                            : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                        }`
                      }
                      title={collapsed ? item.label : undefined}
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Agent Status & Coordinator Profile */}
        <div className="p-3 border-t border-slate-800/80 space-y-3 bg-[#091224]">
          <div className="flex items-center gap-2.5 px-2 py-1.5 rounded-lg bg-slate-800/60">
            <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${statusColor}`} />
            {!collapsed && (
              <div className="flex-1 min-w-0">
                <div className="text-xs font-medium text-white truncate">{statusText}</div>
                <div className="text-[11px] text-slate-400">
                  {agentStatus?.pending_approvals ? `${agentStatus.pending_approvals} pending approval` : "Ready"}
                </div>
              </div>
            )}
          </div>

          <div className="flex items-center justify-between gap-2 px-1">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-full bg-indigo-500/20 border border-indigo-400/30 flex items-center justify-center text-xs font-semibold text-indigo-200 shrink-0">
                AR
              </div>
              {!collapsed && (
                <div className="min-w-0">
                  <div className="text-xs font-medium text-white truncate">
                    {settings?.coordinator_name || "Dr. Ananya Rao"}
                  </div>
                  <div className="text-[11px] text-slate-400 truncate">Placement Coordinator</div>
                </div>
              )}
            </div>
            {!collapsed && (
              <button
                onClick={toggleTheme}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
                title="Toggle light/dark theme"
              >
                {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
              </button>
            )}
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Bar */}
        <header className="h-16 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 px-6 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border ${
                settings?.execution_mode === "live"
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800"
                  : "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800"
              }`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  settings?.execution_mode === "live" ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              {settings?.execution_mode === "live" ? "LIVE MODE (Google Workspace)" : "SANDBOX MODE (Safe Demo)"}
            </span>

            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${
                settings?.autopilot_enabled
                  ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                  : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              <ClipboardCheck className="w-3.5 h-3.5" />
              {settings?.autopilot_enabled ? "Autopilot ON" : "Review Mode"}
            </span>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={handleRunLiveDemo}
              disabled={demoLoading}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm transition-colors"
            >
              <Play className="w-4 h-4 fill-current" />
              {demoLoading ? "Running Demo..." : "Run Sandbox Demo"}
            </button>
          </div>
        </header>

        {/* Page Viewport */}
        <main className="flex-1 overflow-y-auto custom-scrollbar p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
