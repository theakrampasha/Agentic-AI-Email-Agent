import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Mail,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Sliders,
  Trash2,
  Unplug,
  Wifi,
} from 'lucide-react';
import { accountsApi } from '../api/client';
import AddAccountModal from '../components/AddAccountModal';
import { useUI } from '../components/UIModals';

export default function EmailAccounts({ accounts, onRefresh }) {
  const navigate = useNavigate();
  const { confirm, promptPassword, toast: notify } = useUI();
  const [modalOpen, setModalOpen] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [toast, setToast] = useState('');

  const handleAction = async (id, fn, msg) => {
    setBusyId(id);
    setToast('');
    try {
      const res = await fn();
      setToast(typeof msg === 'function' ? msg(res) : msg);
      await onRefresh();
    } catch (err) {
      setToast(err.response?.data?.detail || 'Operation failed.');
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (acc) => {
    promptPassword({
      variant: 'danger',
      title: 'Delete Email Account',
      message: `Reauthentication is required to permanently delete ${acc.email_address} and erase its encrypted credentials.`,
      confirmLabel: 'Delete Account',
      onConfirm: async (pw) => {
        await accountsApi.remove(acc.id, pw);
        notify({ type: 'success', title: 'Account Deleted', message: `${acc.email_address} was removed.` });
        await onRefresh();
      },
    });
  };

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold">Email Accounts</h2>
          <p className="text-sm text-slate-500">
            Connect multiple Gmail, Outlook, Yahoo, or Custom IMAP/SMTP accounts with encrypted credentials
          </p>
        </div>
        <button
          onClick={() => setModalOpen(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium shadow-xs"
        >
          <Plus className="w-4 h-4" />
          Add Email Account
        </button>
      </div>

      {toast && (
        <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-800 text-sm">
          {toast}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {accounts.map((acc) => {
          const isBusy = busyId === acc.id;
          return (
            <div
              key={acc.id}
              className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 shadow-xs space-y-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                    <Mail className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-base">{acc.display_name}</h3>
                    <p className="text-xs text-slate-500">{acc.email_address}</p>
                  </div>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                      acc.connection_status === 'connected'
                        ? 'bg-emerald-100 text-emerald-700'
                        : 'bg-rose-100 text-rose-700'
                    }`}
                  >
                    {acc.connection_status}
                  </span>
                  <span className="text-[11px] text-slate-400 uppercase font-mono">
                    {acc.provider} • {acc.auth_method}
                  </span>
                </div>
              </div>

              {/* Stats */}
              <div className="grid grid-cols-4 gap-2 text-center text-xs bg-slate-50 rounded-lg p-2.5 border border-slate-100">
                <div>
                  <span className="block text-slate-400">Agent</span>
                  <span className="font-semibold capitalize text-indigo-700">
                    {acc.agent_status}
                  </span>
                </div>
                <div>
                  <span className="block text-slate-400">Unread</span>
                  <span className="font-semibold">{acc.unread_count}</span>
                </div>
                <div>
                  <span className="block text-slate-400">Auto-Replied</span>
                  <span className="font-semibold">{acc.auto_replied_count}</span>
                </div>
                <div>
                  <span className="block text-slate-400">Pending</span>
                  <span className="font-semibold">{acc.pending_approval_count}</span>
                </div>
              </div>

              <div className="text-[11px] text-slate-400 flex justify-between">
                <span>
                  Last Sync:{' '}
                  {acc.last_synced_at
                    ? new Date(acc.last_synced_at).toLocaleString()
                    : 'Never'}
                </span>
                {acc.masked_credential && (
                  <span className="font-mono">Key: {acc.masked_credential}</span>
                )}
              </div>

              {/* Actions */}
              <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
                <button
                  disabled={isBusy}
                  onClick={() =>
                    handleAction(
                      acc.id,
                      () => accountsApi.testSaved(acc.id),
                      (r) => `Test: ${r.message}`
                    )
                  }
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                >
                  <Wifi className="w-3.5 h-3.5" /> Test
                </button>
                <button
                  disabled={isBusy}
                  onClick={() =>
                    handleAction(
                      acc.id,
                      () => accountsApi.sync(acc.id),
                      (r) => `Synced ${r.new_emails} new email(s).`
                    )
                  }
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${isBusy ? 'animate-spin' : ''}`} /> Sync Now
                </button>
                <button
                  onClick={() => navigate(`/agent-config?account=${acc.id}`)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                >
                  <Sliders className="w-3.5 h-3.5" /> Configure
                </button>
                {acc.agent_status === 'paused' ? (
                  <button
                    disabled={isBusy}
                    onClick={() =>
                      confirm({
                        variant: 'success',
                        title: 'Resume AI Agent',
                        message: `Resume autonomous monitoring for ${acc.email_address}?`,
                        confirmLabel: 'Resume Agent',
                        onConfirm: () => handleAction(acc.id, () => accountsApi.controlAgent(acc.id, 'resume'), 'Agent resumed.'),
                      })
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-medium"
                  >
                    <Play className="w-3.5 h-3.5" /> Resume
                  </button>
                ) : (
                  <button
                    disabled={isBusy}
                    onClick={() =>
                      confirm({
                        variant: 'warning',
                        title: 'Pause AI Agent',
                        message: `Pause autonomous monitoring for ${acc.email_address}?`,
                        confirmLabel: 'Pause Agent',
                        onConfirm: () => handleAction(acc.id, () => accountsApi.controlAgent(acc.id, 'pause'), 'Agent paused.'),
                      })
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-50 text-amber-700 border border-amber-200 text-xs font-medium"
                  >
                    <Pause className="w-3.5 h-3.5" /> Pause
                  </button>
                )}
                {acc.connection_status === 'connected' ? (
                  <button
                    disabled={isBusy}
                    onClick={() =>
                      confirm({
                        variant: 'warning',
                        title: 'Disconnect Email Account',
                        message: `Disconnect ${acc.email_address} and stop its AI agent?`,
                        confirmLabel: 'Disconnect',
                        onConfirm: () => handleAction(acc.id, () => accountsApi.disconnect(acc.id), 'Disconnected.'),
                      })
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  >
                    <Unplug className="w-3.5 h-3.5" /> Disconnect
                  </button>
                ) : (
                  <button
                    disabled={isBusy}
                    onClick={() =>
                      handleAction(acc.id, () => accountsApi.controlAgent(acc.id, 'start'), 'Connected & started.')
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 text-xs font-medium"
                  >
                    Connect
                  </button>
                )}
                <button
                  disabled={isBusy}
                  onClick={() => handleDelete(acc)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-rose-50 text-rose-700 border border-rose-200 text-xs font-medium ml-auto"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete
                </button>
              </div>
            </div>
          );
        })}
      </div>

      <AddAccountModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSaved={() => onRefresh()}
      />
    </div>
  );
}
