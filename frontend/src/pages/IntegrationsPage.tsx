import React, { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, Plug, RefreshCw, Shield, Unplug, XCircle } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "../api/client";

export const IntegrationsPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [testing, setTesting] = useState<string | null>(null);

  const loadIntegrations = async () => {
    const res = await api.get("/integrations");
    setData(res.data);
  };

  useEffect(() => {
    loadIntegrations().catch(() => toast.error("Could not load integration status."));
    const outcome = new URLSearchParams(window.location.search).get("oauth");
    if (outcome) {
      if (outcome === "connected") toast.success("Google account authorized.");
      else toast.error("Google authorization did not complete. Check the account, consent and OAuth setup.");
      window.history.replaceState(null, "", window.location.pathname);
    }
  }, []);

  const handleConnectGoogle = async (provider = "gmail") => {
    try {
      const res = await api.get("/auth/google/connect", { params: { provider } });
      window.location.href = res.data.auth_url;
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Configure GOOGLE_CLIENT_ID & GOOGLE_CLIENT_SECRET in .env first.");
    }
  };

  const handleTest = async (provider: string) => {
    setTesting(provider);
    try {
      const res = await api.post(`/integrations/${provider}/test`);
      if (res.data.ok) {
        toast.success(res.data.message);
      } else {
        toast.error(res.data.message || "Connection test failed");
      }
      loadIntegrations();
    } finally {
      setTesting(null);
    }
  };

  const handleDisconnect = async (provider: string) => {
    await api.post("/auth/google/disconnect");
    toast.success("Disconnected the shared Google account.");
    loadIntegrations();
  };

  if (!data) return <div className="h-48 rounded-xl bg-slate-200 dark:bg-slate-800 animate-pulse" />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Plug className="w-5 h-5 text-indigo-600" />
            Integrations & Google Workspace OAuth 2.0
          </h1>
          <p className="text-sm text-slate-500">
            Least-privilege OAuth 2.0 connections for Gmail, Sheets, Forms, Calendar, and Gemini AI.
          </p>
        </div>

        <button
          onClick={() => handleConnectGoogle()}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
        >
          <ExternalLink className="w-4 h-4" />
          Connect Google Account
        </button>
        {data.google_oauth_configured && (
          <button onClick={() => handleConnectGoogle("gmail_send")} className="text-sm text-indigo-600">
            Authorize Gmail sending
          </button>
        )}
      </div>

      {!data.google_oauth_configured && (
        <div className="p-4 rounded-xl border border-amber-200 dark:border-amber-800 bg-amber-50/70 dark:bg-amber-950/30 text-xs text-amber-800 dark:text-amber-200 space-y-1">
          <div className="font-semibold">Google OAuth 2.0 Client Credentials Not Set in .env</div>
          <p>
            To enable Live Mode with real Gmail, Sheets, Forms, and Calendar, set{" "}
            <code className="font-mono bg-white/70 dark:bg-slate-900 px-1 rounded">GOOGLE_CLIENT_ID</code> and{" "}
            <code className="font-mono bg-white/70 dark:bg-slate-900 px-1 rounded">GOOGLE_CLIENT_SECRET</code> in{" "}
            <code className="font-mono">.env</code> and restart the backend. The sandbox is available without Google credentials.
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {data.items.map((item: any) => (
          <div
            key={item.provider}
            className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm flex flex-col justify-between gap-4"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-slate-900 dark:text-white">{item.display_name}</h3>
                <span
                  className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${
                    item.is_connected
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {item.is_connected ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
                  {item.status}
                </span>
              </div>

              {item.account_email && (
                <div className="text-xs text-slate-500">Authorized Account: <strong>{item.account_email}</strong></div>
              )}

              <div className="text-xs text-slate-600 dark:text-slate-300">
                {item.last_error ? (
                  <span className="text-red-600">Error: {item.last_error}</span>
                ) : (
                  item.last_operation_summary
                )}
              </div>

              {item.last_operation_at && (
                <p className="text-xs text-slate-500">Last verified operation {new Date(item.last_operation_at).toLocaleString()}</p>
              )}
              <div className="pt-1">
                <div className="flex items-center gap-1 text-[11px] text-slate-400 mb-1">
                  <Shield className="w-3 h-3" /> Required OAuth Scopes (Least Privilege):
                </div>
                <div className="flex flex-wrap gap-1">
                  {item.scopes.map((sc: string) => (
                    <span key={sc} className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-mono text-[10px] text-slate-500">
                      {sc.replace("https://www.googleapis.com/auth/", "")}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
              <button
                onClick={() => handleTest(item.provider)}
                disabled={testing === item.provider}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${testing === item.provider ? "animate-spin" : ""}`} />
                Test Connection
              </button>
              {!item.is_connected && item.provider !== "gemini" && data.google_oauth_configured && (
                <button onClick={() => handleConnectGoogle(item.provider)} className="text-xs font-semibold text-indigo-600">
                  Authorize permissions
                </button>
              )}
              {item.is_connected && item.provider === "gmail" && (
                <button
                  onClick={() => handleDisconnect(item.provider)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-50 text-red-700 text-xs font-medium hover:bg-red-100"
                >
                  <Unplug className="w-3.5 h-3.5" />
                  Disconnect
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
