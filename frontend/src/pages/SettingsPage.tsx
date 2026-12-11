import React, { useEffect, useState } from "react";
import { Save, Settings as SettingsIcon } from "lucide-react";
import toast from "react-hot-toast";
import { useAppContext } from "../context/AppContext";

export const SettingsPage: React.FC = () => {
  const { settings, updateSettings, theme, toggleTheme } = useAppContext();
  const [name, setName] = useState("");
  const [manualMin, setManualMin] = useState("45");
  const [mode, setMode] = useState<"sandbox" | "live">("sandbox");
  const [autopilot, setAutopilot] = useState(false);

  useEffect(() => {
    if (settings) {
      setName(settings.coordinator_name);
      setManualMin(String(settings.manual_completion_minutes));
      setMode(settings.execution_mode);
      setAutopilot(settings.autopilot_enabled);
    }
  }, [settings]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    await updateSettings({
      coordinator_name: name,
      manual_completion_minutes: parseFloat(manualMin),
      execution_mode: mode,
      autopilot_enabled: autopilot,
    });
    toast.success("Coordinator settings saved");
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <SettingsIcon className="w-5 h-5 text-indigo-600" />
          System & Agent Settings
        </h1>
        <p className="text-sm text-slate-500">
          Configure Sandbox vs Live execution mode, Autopilot safety controls, and coordinator preferences.
        </p>
      </div>

      <form onSubmit={handleSave} className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-5 shadow-sm">
        <div>
          <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
            Coordinator Display Name
          </label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
              Execution Mode
            </label>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as "sandbox" | "live")}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value="sandbox">SANDBOX MODE (Safe Local Artifacts)</option>
              <option value="live">LIVE MODE (Google Workspace APIs)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
              Manual Baseline Time per Drive (min)
            </label>
            <input
              type="number"
              step="0.5"
              min="1"
              value={manualMin}
              onChange={(e) => setManualMin(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>
        </div>

        <div className="flex items-center justify-between p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700">
          <div>
            <div className="text-sm font-semibold">Autopilot Execution Mode</div>
            <div className="text-xs text-slate-500">
              When enabled, validated low-risk workflows run automatically; ambiguous or conflicting drives still route to coordinator review.
            </div>
          </div>
          <input
            type="checkbox"
            checked={autopilot}
            onChange={(e) => setAutopilot(e.target.checked)}
            className="w-5 h-5 accent-indigo-600"
          />
        </div>

        <div className="flex items-center justify-between p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700">
          <div>
            <div className="text-sm font-semibold">Appearance Theme</div>
            <div className="text-xs text-slate-500">Current: {theme === "dark" ? "Dark Mode" : "Light Mode"}</div>
          </div>
          <button
            type="button"
            onClick={toggleTheme}
            className="px-3.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 text-xs font-semibold"
          >
            Switch to {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>

        <button
          type="submit"
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
        >
          <Save className="w-4 h-4" />
          Save Settings
        </button>
      </form>
    </div>
  );
};
