import React, { useEffect, useState } from 'react';
import { Activity, RefreshCw } from 'lucide-react';
import { monitoringApi } from '../api/client';

export default function AgentActivity({ selectedAccountId }) {
  const [logs, setLogs] = useState([]);
  const [autoRefresh, setAutoRefresh] = useState(true);

  const loadLogs = async () => {
    const data = await monitoringApi.listActivity(selectedAccountId || undefined, 50);
    setLogs(data);
  };

  useEffect(() => {
    loadLogs();
    if (!autoRefresh) return;
    const timer = setInterval(loadLogs, 8000);
    return () => clearInterval(timer);
  }, [selectedAccountId, autoRefresh]);

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold">Agent Activity Monitor</h2>
          <p className="text-sm text-slate-500">
            Real-time observable events from background monitoring and tool execution
          </p>
        </div>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-xs font-medium">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
            />
            Live Auto-Refresh
          </label>
          <button
            onClick={loadLogs}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 text-xs font-medium"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      <div className="bg-white text-slate-900 rounded-xl border border-slate-200 divide-y divide-slate-100">
        {logs.map((log) => (
          <div key={log.id} className="p-4 flex items-center justify-between gap-4 text-xs">
            <div className="flex items-center gap-3">
              <Activity className="w-4 h-4 text-indigo-600 shrink-0" />
              <div>
                <span className="font-semibold text-slate-900">{log.event_type}</span>
                <p className="text-slate-600">{log.message}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 shrink-0">
              <span
                className={`px-2 py-0.5 rounded-full font-medium ${
                  log.status === 'success'
                    ? 'bg-emerald-100 text-emerald-700'
                    : log.status === 'error'
                    ? 'bg-rose-100 text-rose-700'
                    : log.status === 'warning'
                    ? 'bg-amber-100 text-amber-700'
                    : 'bg-slate-100 text-slate-700'
                }`}
              >
                {log.status}
              </span>
              <span className="text-slate-400">
                {new Date(log.created_at).toLocaleString()}
              </span>
            </div>
          </div>
        ))}
        {logs.length === 0 && (
          <div className="p-8 text-center text-sm text-slate-400">
            No agent activity events recorded yet.
          </div>
        )}
      </div>
    </div>
  );
}
