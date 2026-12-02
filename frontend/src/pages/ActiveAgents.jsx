import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, Bot, Pause, Play, Sliders } from 'lucide-react';
import { accountsApi } from '../api/client';
import { FilterToolbar, PageHeader } from '../components/DetailPageControls';
import { useUI } from '../components/UIModals';

const STATUS_BADGES = {
  active: 'bg-emerald-100 text-emerald-700',
  running: 'bg-amber-100 text-amber-800',
  idle: 'bg-amber-50 text-amber-700',
  paused: 'bg-slate-200 text-slate-700',
  offline: 'bg-slate-200 text-slate-600',
  error: 'bg-rose-100 text-rose-700',
};

export default function ActiveAgents({ selectedAccountId, onMutate }) {
  const navigate = useNavigate();
  const { confirm, toast } = useUI();
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [busyId, setBusyId] = useState(null);

  const loadAgents = async () => {
    setLoading(true);
    try {
      const res = await accountsApi.listAgents({
        account_id: selectedAccountId || undefined,
        status: statusFilter || undefined,
        search: search.trim() || undefined,
      });
      setAgents(res.items || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAgents();
  }, [selectedAccountId, statusFilter, search]);

  const handleControl = async (accId, action) => {
    confirm({
      variant: action === 'pause' ? 'warning' : 'success',
      title: `${action.charAt(0).toUpperCase() + action.slice(1)} AI Agent`,
      message: `Are you sure you want to ${action} this AI agent?`,
      confirmLabel: `${action.charAt(0).toUpperCase() + action.slice(1)} Agent`,
      onConfirm: async () => {
        await accountsApi.controlAgent(accId, action);
        toast({ type: 'success', title: 'Agent Updated', message: `Agent ${action}d successfully.` });
        await loadAgents();
        onMutate?.();
      },
    });
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <PageHeader
        title="Active AI Agents"
        subtitle="Monitor and control autonomous background email agents across connected accounts"
        onRefresh={loadAgents}
        loading={loading}
      />

      <FilterToolbar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search agent or email address..."
        onClear={() => {
          setSearch('');
          setStatusFilter('');
        }}
      >
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All States</option>
          <option value="active">Active</option>
          <option value="running">Running</option>
          <option value="paused">Paused</option>
          <option value="offline">Offline</option>
          <option value="error">Error</option>
        </select>
      </FilterToolbar>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {agents.map((ag) => (
          <div
            key={ag.account_id}
            className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-4 shadow-xs"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                  <Bot className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-semibold text-base">{ag.agent_name}</h3>
                  <p className="text-xs text-slate-500">
                    {ag.email_address} ({ag.provider})
                  </p>
                </div>
              </div>
              <span
                className={`px-2.5 py-0.5 rounded-full text-xs font-medium capitalize ${
                  STATUS_BADGES[ag.agent_status] || 'bg-slate-100 text-slate-700'
                }`}
              >
                {ag.agent_status}
              </span>
            </div>

            <div className="grid grid-cols-4 gap-2 text-center text-xs bg-slate-50 rounded-lg p-2.5 border border-slate-100">
              <div>
                <span className="block text-slate-400">Processed</span>
                <span className="font-semibold">{ag.emails_processed}</span>
              </div>
              <div>
                <span className="block text-slate-400">Auto-Sent</span>
                <span className="font-semibold text-emerald-700">{ag.auto_replies_sent}</span>
              </div>
              <div>
                <span className="block text-slate-400">Pending</span>
                <span className="font-semibold text-amber-700">{ag.pending_approvals}</span>
              </div>
              <div>
                <span className="block text-slate-400">Failed</span>
                <span className="font-semibold text-rose-700">{ag.failed_operations}</span>
              </div>
            </div>

            <div className="text-[11px] text-slate-500 space-y-0.5">
              <p>Monitoring Interval: Every {ag.monitoring_interval_minutes} min</p>
              <p>Last Execution: {ag.last_execution ? new Date(ag.last_execution).toLocaleString() : 'Never'}</p>
              <p>Next Scheduled: {ag.next_execution ? new Date(ag.next_execution).toLocaleString() : 'Pending'}</p>
            </div>

            <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
              {!ag.agent_enabled && (
                <button
                  disabled={busyId === ag.account_id}
                  onClick={() => handleControl(ag.account_id, 'start')}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium"
                >
                  <Play className="w-3.5 h-3.5" /> Start Agent
                </button>
              )}
              {ag.agent_enabled && ag.agent_status === 'paused' && (
                <button
                  disabled={busyId === ag.account_id}
                  onClick={() => handleControl(ag.account_id, 'resume')}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium"
                >
                  <Play className="w-3.5 h-3.5" /> Resume Agent
                </button>
              )}
              {ag.agent_enabled && ag.agent_status !== 'paused' && (
                <button
                  disabled={busyId === ag.account_id}
                  onClick={() => handleControl(ag.account_id, 'pause')}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-amber-50 text-amber-700 border border-amber-200 text-xs font-medium"
                >
                  <Pause className="w-3.5 h-3.5" /> Pause Agent
                </button>
              )}
              <button
                onClick={() => navigate(`/agent-config?account=${ag.account_id}`)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
              >
                <Sliders className="w-3.5 h-3.5" /> Configure
              </button>
              <button
                onClick={() => navigate('/activity')}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
              >
                <Activity className="w-3.5 h-3.5" /> View Activity
              </button>
            </div>
          </div>
        ))}
        {!loading && agents.length === 0 && (
          <div className="col-span-2 bg-white text-slate-400 rounded-xl border border-slate-200 p-10 text-center text-sm">
            No agents match your filter criteria.
          </div>
        )}
      </div>
    </div>
  );
}
