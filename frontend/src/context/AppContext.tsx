import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { api, AgentStatusState, AppSettingsState } from "../api/client";

interface AppContextType {
  theme: "light" | "dark";
  toggleTheme: () => void;
  settings: AppSettingsState | null;
  agentStatus: AgentStatusState | null;
  refreshAppState: () => Promise<void>;
  updateSettings: (patch: Partial<AppSettingsState>) => Promise<void>;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem("campuspilot_theme");
    return saved === "dark" ? "dark" : "light";
  });
  const [settings, setSettings] = useState<AppSettingsState | null>(null);
  const [agentStatus, setAgentStatus] = useState<AgentStatusState | null>(null);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    localStorage.setItem("campuspilot_theme", theme);
  }, [theme]);

  const refreshAppState = useCallback(async () => {
    try {
      const [sRes, aRes] = await Promise.all([api.get("/settings"), api.get("/agent/status")]);
      setSettings(sRes.data);
      setAgentStatus(aRes.data);
    } catch {
      // Backend might be initializing on initial render
    }
  }, []);

  useEffect(() => {
    refreshAppState();
    const timer = setInterval(refreshAppState, 8000);
    return () => clearInterval(timer);
  }, [refreshAppState]);

  const toggleTheme = () => setTheme((prev) => (prev === "light" ? "dark" : "light"));

  const updateSettings = async (patch: Partial<AppSettingsState>) => {
    const res = await api.put("/settings", patch);
    setSettings(res.data);
    await refreshAppState();
  };

  return (
    <AppContext.Provider
      value={{ theme, toggleTheme, settings, agentStatus, refreshAppState, updateSettings }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useAppContext = () => {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppContext must be used inside AppProvider");
  return ctx;
};
