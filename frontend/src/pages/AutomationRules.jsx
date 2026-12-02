import React, { useEffect, useState } from 'react';
import { Plus, Power, ShieldAlert, Trash2, Workflow } from 'lucide-react';
import { monitoringApi, rulesApi } from '../api/client';
import { useUI } from '../components/UIModals';

const ACTIONS = [
  { value: 'generate_draft', label: 'Generate a Draft (Default)' },
  { value: 'request_human_approval', label: 'Request Human Approval' },
  { value: 'auto_acknowledge', label: 'Automatic Non-Committal Acknowledgement' },
  { value: 'auto_send_template', label: 'Automatically Send Approved Template' },
  { value: 'auto_send_ai_low_risk', label: 'Generate & Send Permitted Low-Risk AI Reply' },
  { value: 'mark_high_priority', label: 'Mark as High Priority' },
  { value: 'ignore', label: 'Ignore Email' },
  { value: 'notify_user', label: 'Notify User' },
];

export default function AutomationRules({ accounts, selectedAccountId }) {
  const { confirm, toast } = useUI();
  const [rules, setRules] = useState([]);
  const [categories, setCategories] = useState([]);
  const [form, setForm] = useState({
    account_id: selectedAccountId || accounts[0]?.id || '',
    name: '',
    category: '',
    subject_contains: '',
    sender_domain: '',
    is_unread: true,
    action: 'generate_draft',
    template_body: '',
  });

  const loadRules = async () => {
    const data = await rulesApi.list(selectedAccountId || undefined);
    setRules(data);
  };

  useEffect(() => {
    loadRules();
    monitoringApi.getTones().then((d) => setCategories(d.categories || []));
  }, [selectedAccountId]);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.account_id || !form.name.trim()) return;
    const conditions = {};
    if (form.category) conditions.category = form.category;
    if (form.subject_contains) conditions.subject_contains = form.subject_contains;
    if (form.sender_domain) conditions.sender_domain = form.sender_domain;
    if (form.is_unread) conditions.is_unread = true;

    await rulesApi.create({
      account_id: Number(form.account_id),
      name: form.name,
      conditions,
      action: form.action,
      template_body: form.template_body || null,
    });
    setForm({ ...form, name: '', subject_contains: '', sender_domain: '', template_body: '' });
    await loadRules();
  };

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Automation Rules</h2>
        <p className="text-sm text-slate-500">
          Define condition/action rules for email triage and controlled automatic replies
        </p>
      </div>

      <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-start gap-2.5">
        <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
        <span>
          <strong>Safety Guardrail:</strong> Financial transactions, bank details, legal agreements, OTPs/passwords, employment offers, security alerts, and escalations are <strong>always</strong> routed to Human Approval regardless of rule settings.
        </span>
      </div>

      {/* Create Rule Form */}
      <form
        onSubmit={handleCreate}
        className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-4"
      >
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Plus className="w-4 h-4 text-indigo-600" />
          New Automation Rule
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <select
            required
            value={form.account_id}
            onChange={(e) => setForm({ ...form, account_id: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg bg-white"
          >
            <option value="">Select Account</option>
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>{a.display_name}</option>
            ))}
          </select>
          <input
            type="text"
            required
            placeholder="Rule Name (e.g. Welcome New Customers)"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg"
          />
          <select
            value={form.action}
            onChange={(e) => setForm({ ...form, action: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg bg-white"
          >
            {ACTIONS.map((a) => (
              <option key={a.value} value={a.value}>{a.label}</option>
            ))}
          </select>
          <select
            value={form.category}
            onChange={(e) => setForm({ ...form, category: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg bg-white"
          >
            <option value="">Any Category</option>
            {categories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <input
            type="text"
            placeholder="Subject contains keyword"
            value={form.subject_contains}
            onChange={(e) => setForm({ ...form, subject_contains: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg"
          />
          <input
            type="text"
            placeholder="Sender domain (e.g. partner.com)"
            value={form.sender_domain}
            onChange={(e) => setForm({ ...form, sender_domain: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg"
          />
        </div>
        {form.action === 'auto_send_template' && (
          <textarea
            rows={3}
            placeholder="Approved template body..."
            value={form.template_body}
            onChange={(e) => setForm({ ...form, template_body: e.target.value })}
            className="w-full p-3 text-xs border border-slate-200 rounded-lg"
          />
        )}
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
        >
          Create Rule
        </button>
      </form>

      {/* Rules List */}
      <div className="space-y-3">
        {rules.map((rule) => (
          <div
            key={rule.id}
            className="bg-white text-slate-900 rounded-xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-4"
          >
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Workflow className="w-4 h-4 text-indigo-600" />
                <span className="font-semibold text-sm">{rule.name}</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                    rule.is_enabled
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-slate-200 text-slate-600'
                  }`}
                >
                  {rule.is_enabled ? 'Enabled' : 'Disabled'}
                </span>
              </div>
              <p className="text-xs text-slate-500 font-mono">
                Action: {rule.action} • Conditions: {JSON.stringify(rule.conditions)}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() =>
                  confirm({
                    variant: rule.is_enabled ? 'warning' : 'info',
                    title: rule.is_enabled ? 'Disable Automation Rule' : 'Enable Automation Rule',
                    message: `${rule.is_enabled ? 'Disable' : 'Enable'} rule "${rule.name}"?`,
                    confirmLabel: rule.is_enabled ? 'Disable' : 'Enable',
                    onConfirm: async () => {
                      if (rule.is_enabled) await rulesApi.disable(rule.id);
                      else await rulesApi.enable(rule.id);
                      toast({
                        type: 'success',
                        title: 'Rule Updated',
                        message: `Rule "${rule.name}" ${rule.is_enabled ? 'disabled' : 'enabled'}.`,
                      });
                      await loadRules();
                    },
                  })
                }
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
              >
                <Power className="w-3.5 h-3.5" />
                {rule.is_enabled ? 'Disable' : 'Enable'}
              </button>
              <button
                onClick={() =>
                  confirm({
                    variant: 'danger',
                    title: 'Delete Automation Rule',
                    message: `Permanently delete automation rule "${rule.name}"?`,
                    confirmLabel: 'Delete Rule',
                    onConfirm: async () => {
                      await rulesApi.remove(rule.id);
                      toast({ type: 'success', title: 'Rule Deleted', message: `"${rule.name}" removed.` });
                      await loadRules();
                    },
                  })
                }
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-50 text-rose-700 border border-rose-200 text-xs font-medium"
              >
                <Trash2 className="w-3.5 h-3.5" /> Delete
              </button>
            </div>
          </div>
        ))}
        {rules.length === 0 && (
          <div className="bg-white text-slate-400 rounded-xl border border-slate-200 p-8 text-center text-sm">
            No automation rules configured yet. Default behavior is Draft + Human Approval.
          </div>
        )}
      </div>
    </div>
  );
}
