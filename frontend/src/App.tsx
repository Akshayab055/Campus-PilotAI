import React, { useEffect, useState } from "react";
import { api } from "./api/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Toaster } from "react-hot-toast";
import { Layout } from "./components/Layout";
import { AppProvider } from "./context/AppContext";
import { AgentCommandCenterPage } from "./pages/AgentCommandCenterPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { CalendarPage } from "./pages/CalendarPage";
import { DrivesPage } from "./pages/DrivesPage";
import { EligibilityPage } from "./pages/EligibilityPage";
import { InboxPage } from "./pages/InboxPage";
import { IntegrationsPage } from "./pages/IntegrationsPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RegistrationsPage } from "./pages/RegistrationsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { StudentsPage } from "./pages/StudentsPage";
import { WorkflowsPage } from "./pages/WorkflowsPage";

function CoordinatorSignIn({ onSignIn }: { onSignIn: () => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <main className="min-h-screen grid place-items-center bg-slate-100 p-5">
      <form className="w-full max-w-sm rounded-2xl bg-white p-8 shadow-lg space-y-5" onSubmit={async (event) => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        setBusy(true);
        setError("");
        try {
          await api.post("/auth/login", { email: fields.get("email"), password: fields.get("password") });
          onSignIn();
        } catch {
          setError("Could not sign in. Check your coordinator credentials and whether the backend is running.");
        } finally { setBusy(false); }
      }}>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">CampusPilot AI</h1>
          <p className="mt-1 text-sm text-slate-500">Sign in to the coordinator workspace.</p>
        </div>
        <label className="block text-sm font-medium">Coordinator email
          <input className="mt-1 w-full rounded-lg border p-2" name="email" type="email" autoComplete="username" required />
        </label>
        <label className="block text-sm font-medium">Password
          <input className="mt-1 w-full rounded-lg border p-2" name="password" type="password" autoComplete="current-password" required />
        </label>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <button disabled={busy} className="w-full rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white disabled:opacity-50">
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </main>
  );
}

export const App: React.FC = () => {
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  useEffect(() => {
    api.get("/auth/me").then(() => setSignedIn(true)).catch(() => setSignedIn(false));
    const interceptor = api.interceptors.response.use(undefined, (error) => {
      if (error.response?.status === 401 && error.config?.url !== "/auth/login") setSignedIn(false);
      return Promise.reject(error);
    });
    return () => api.interceptors.response.eject(interceptor);
  }, []);
  if (signedIn === null) return <p className="p-8">Opening CampusPilot AI...</p>;
  if (!signedIn) return <CoordinatorSignIn onSignIn={() => setSignedIn(true)} />;

  return (
    <AppProvider>
      <BrowserRouter>
        <Toaster position="top-right" />
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route index element={<OverviewPage />} />
            <Route path="agent" element={<AgentCommandCenterPage />} />
            <Route path="inbox" element={<InboxPage />} />
            <Route path="drives" element={<DrivesPage />} />
            <Route path="students" element={<StudentsPage />} />
            <Route path="eligibility" element={<EligibilityPage />} />
            <Route path="workflows" element={<WorkflowsPage />} />
            <Route path="registrations" element={<RegistrationsPage />} />
            <Route path="calendar" element={<CalendarPage />} />
            <Route path="notifications" element={<NotificationsPage />} />
            <Route path="analytics" element={<AnalyticsPage />} />
            <Route path="integrations" element={<IntegrationsPage />} />
            <Route path="audit-logs" element={<AuditLogsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
};

export default App;
