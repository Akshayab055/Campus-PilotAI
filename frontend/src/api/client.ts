import axios from "axios";

export const api = axios.create({
  baseURL: "/api",
  timeout: 30000,
});

export interface AppSettingsState {
  execution_mode: "sandbox" | "live";
  autopilot_enabled: boolean;
  manual_completion_minutes: number;
  coordinator_name: string;
  pause_future_processing: boolean;
  gemini_configured: boolean;
  google_oauth_configured: boolean;
}

export interface AgentStatusState {
  gmail_monitoring: boolean;
  gmail_account: string | null;
  gmail_detected_count: number;
  gmail_last_sync: string | null;
  gmail_sync_error: string | null;
  gmail_next_sync: string | null;
  agent_status: "online" | "running" | "waiting_approval" | "paused";
  paused: boolean;
  execution_mode: "sandbox" | "live";
  autopilot_enabled: boolean;
  pending_approvals: number;
  current_workflow: any;
}
