import React, { useEffect, useState } from 'react';
import { Pause, Play, Save, Shield, Sparkles } from 'lucide-react';
import { accountsApi, monitoringApi } from '../api/client';
import { useUI } from '../components/UIModals';

const INTERVALS = [1, 5, 10, 15, 30, 60];
const LANGUAGES = ['Auto-detect', 'English', 'Kannada', 'Hindi', 'Telugu', 'Tamil', 'Marathi', 'Custom'];

export default function AgentConfig({ accounts, selectedAccountId }) {
  const { promptPassword, toast: showToast } = useUI();
  const [accountId, setAccountId] = useState(selectedAccountId || accounts[0]?.id || null);
  const [config, setConfig] = useState(null);
  const [sig, setSig] = useState(null);
  const [sigPreview, setSigPreview] = useState('');
  const [toneMeta, setToneMeta] = useState({
    tones: [],
    tone_samples: {},
    lengths: [],
    categories: [],
    response_modes: [
      'Automatic Low-Risk Reply',
      'Automatic Acknowledgement',
      'Human Approval Required',
      'Draft Only',
      'Ignore',
    ],
  });
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState('');

  useEffect(() => {
    if (selectedAccountId) setAccountId(selectedAccountId);
    else if (!accountId && accounts[0]?.id) setAccountId(accounts[0].id);
  }, [selectedAccountId, accounts]);

  useEffect(() => {
    monitoringApi.getTones().then(setToneMeta);
  }, []);

  useEffect(() => {
    if (!accountId) return;
    accountsApi.getAgentConfig(accountId).then(setConfig);
    accountsApi.getSignature(accountId).then((res) => {
      setSig(res.signature);
      setSigPreview(res.preview);
    });
  }, [accountId]);

  const persistConfig = async (payload) => {
    setSaving(true);
    setToast('');
    try {
      const updated = await accountsApi.updateAgentConfig(accountId, payload);
      setConfig(updated);
      if (sig) {
        const sigRes = await accountsApi.updateSignature(accountId, sig);
        setSig(sigRes.signature);
        setSigPreview(sigRes.preview);
      }
      showToast({
        type: 'success',
        title: 'Configuration Saved',
        message: 'Agent configuration, tone, welcome automation, and signature saved.',
      });
    } catch (err) {
      setToast(err.response?.data?.detail || 'Failed to save configuration.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveConfig = async () => {
    if (!config || !accountId) return;
    if (config.rule_based_auto_reply) {
      promptPassword({
        variant: 'warning',
        title: 'Confirm Automatic Reply Settings',
        message: 'Reauthentication is required before saving rule-based automatic reply settings.',
        confirmLabel: 'Confirm & Save',
        onConfirm: async (pw) => {
          await persistConfig({ ...config, reauth_password: pw });
        },
      });
      return;
    }
    await persistConfig({ ...config });
  };

  if (!accountId || !config) {
    return (
      <div className="p-6 text-sm text-slate-500">
        Connect or select an email account first to configure its AI agent.
      </div>
    );
  }

  const wc = config.welcome_config || {};

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold">Agent Configuration</h2>
          <p className="text-sm text-slate-500">
            Configure monitoring, reply tone, language, welcome automation, and signature per account
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <select
            value={accountId}
            onChange={(e) => setAccountId(Number(e.target.value))}
            className="px-3 py-2 rounded-lg border border-slate-200 bg-white text-slate-800 text-xs font-medium"
          >
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.display_name} ({a.email_address})
              </option>
            ))}
          </select>

          <button
            onClick={handleSaveConfig}
            disabled={saving}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Configuration'}
          </button>
        </div>
      </div>

      {toast && (
        <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-800 text-sm">
          {toast}
        </div>
      )}

      {/* Agent Controls & Monitoring Interval */}
      <div className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold">Agent Controls & Monitoring</h3>
          <div className="flex gap-2">
            <button
              onClick={async () => {
                const res = await accountsApi.controlAgent(accountId, 'resume');
                setConfig({ ...config, agent_enabled: res.agent_enabled, agent_status: res.agent_status });
              }}
              className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-emerald-50 text-emerald-700 text-xs font-medium border border-emerald-200"
            >
              <Play className="w-3.5 h-3.5" /> Start / Resume
            </button>
            <button
              onClick={async () => {
                const res = await accountsApi.controlAgent(accountId, 'pause');
                setConfig({ ...config, agent_status: res.agent_status });
              }}
              className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-amber-50 text-amber-700 text-xs font-medium border border-amber-200"
            >
              <Pause className="w-3.5 h-3.5" /> Pause
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
          {[
            ['agent_enabled', 'Enable AI Agent'],
            ['auto_monitoring', 'Auto Monitoring'],
            ['auto_classification', 'Auto Classification'],
            ['auto_draft_generation', 'Auto Draft Generation'],
            ['rule_based_auto_reply', 'Rule-Based Auto-Reply'],
          ].map(([key, label]) => (
            <label
              key={key}
              className="flex items-center gap-2 p-3 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer"
            >
              <input
                type="checkbox"
                checked={!!config[key]}
                onChange={(e) => setConfig({ ...config, [key]: e.target.checked })}
              />
              <span className="font-medium">{label}</span>
            </label>
          ))}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block font-medium text-slate-600 mb-1">
              Monitoring Interval (minutes)
            </label>
            <div className="flex gap-2">
              <select
                value={INTERVALS.includes(config.monitoring_interval_minutes) ? config.monitoring_interval_minutes : 'custom'}
                onChange={(e) => {
                  if (e.target.value !== 'custom') {
                    setConfig({ ...config, monitoring_interval_minutes: Number(e.target.value) });
                  }
                }}
                className="flex-1 px-3 py-2 rounded-lg border border-slate-200 bg-white"
              >
                {INTERVALS.map((m) => (
                  <option key={m} value={m}>Every {m} minute{m > 1 ? 's' : ''}</option>
                ))}
                <option value="custom">Custom</option>
              </select>
              <input
                type="number"
                min={1}
                max={1440}
                value={config.monitoring_interval_minutes}
                onChange={(e) =>
                  setConfig({ ...config, monitoring_interval_minutes: Number(e.target.value) })
                }
                className="w-20 px-2.5 py-2 rounded-lg border border-slate-200"
              />
            </div>
          </div>

          <div>
            <label className="block font-medium text-slate-600 mb-1">Response Length</label>
            <select
              value={config.response_length}
              onChange={(e) => setConfig({ ...config, response_length: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white"
            >
              {(toneMeta.lengths || ['Very Short', 'Short', 'Medium', 'Detailed']).map((l) => (
                <option key={l} value={l}>{l}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block font-medium text-slate-600 mb-1">Language</label>
            <select
              value={config.language}
              onChange={(e) => setConfig({ ...config, language: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white"
            >
              {LANGUAGES.map((lang) => (
                <option key={lang} value={lang}>{lang}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* 12-Tone Selector & Sample Preview */}
      <div className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-indigo-600" />
            <h3 className="text-sm font-semibold">Reply Tone Configuration</h3>
          </div>
          <label className="flex items-center gap-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={!!config.smart_tone_selection}
              onChange={(e) => setConfig({ ...config, smart_tone_selection: e.target.checked })}
            />
            Smart Tone Selection (auto-match by email category)
          </label>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-2.5">
          {(toneMeta.tones || []).map((tone) => (
            <button
              key={tone}
              type="button"
              onClick={() => setConfig({ ...config, reply_tone: tone })}
              className={`px-3 py-2 rounded-lg border text-xs font-medium transition ${
                config.reply_tone === tone
                  ? 'bg-indigo-600 text-white border-indigo-600'
                  : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
              }`}
            >
              {tone}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Sample Response ({config.reply_tone})
            </label>
            <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 text-xs whitespace-pre-wrap text-slate-700 h-32 overflow-y-auto">
              {toneMeta.tone_samples?.[config.reply_tone] || 'Select a tone to preview.'}
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Custom Tone Instructions
            </label>
            <textarea
              rows={5}
              value={config.custom_tone_instructions || ''}
              onChange={(e) => setConfig({ ...config, custom_tone_instructions: e.target.value })}
              placeholder="Reply professionally and politely. Welcome new customers, thank them for contacting us, and keep responses concise."
              className="w-full p-3 rounded-lg border border-slate-200 text-xs"
            />
          </div>
        </div>
      </div>

      {/* Welcome Email Automation & Signature */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Welcome Email Automation</h3>
            <label className="flex items-center gap-1.5 text-xs">
              <input
                type="checkbox"
                checked={!!config.welcome_enabled}
                onChange={(e) => setConfig({ ...config, welcome_enabled: e.target.checked })}
              />
              Enabled
            </label>
          </div>
          {[
            ['greeting', 'Greeting'],
            ['welcome_message', 'Welcome Message'],
            ['company_intro', 'Company Introduction'],
            ['product_info', 'Product / Service Info'],
            ['contact_details', 'Contact Details'],
            ['closing_message', 'Closing Message'],
          ].map(([field, label]) => (
            <div key={field}>
              <label className="block text-[11px] font-medium text-slate-500 mb-0.5">{label}</label>
              <input
                type="text"
                value={wc[field] || ''}
                onChange={(e) =>
                  setConfig({ ...config, welcome_config: { ...wc, [field]: e.target.value } })
                }
                className="w-full px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg"
              />
            </div>
          ))}
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs whitespace-pre-wrap text-slate-700">
            {`${wc.greeting || 'Dear Customer,'}\n\n${wc.welcome_message || ''}\n${wc.company_intro || ''}\n\n${wc.closing_message || ''}`}
          </div>
        </div>

        {/* Email Signature */}
        {sig && (
          <div className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Email Signature Management</h3>
              <label className="flex items-center gap-1.5 text-xs">
                <input
                  type="checkbox"
                  checked={!!sig.is_enabled}
                  onChange={(e) => setSig({ ...sig, is_enabled: e.target.checked })}
                />
                Auto-Append
              </label>
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              {[
                ['full_name', 'Full Name'],
                ['designation', 'Designation'],
                ['company_name', 'Company Name'],
                ['phone', 'Phone'],
                ['website', 'Website'],
                ['email_address', 'Email'],
                ['closing_greeting', 'Closing Greeting'],
              ].map(([field, label]) => (
                <div key={field}>
                  <label className="block text-[11px] text-slate-500 mb-0.5">{label}</label>
                  <input
                    type="text"
                    value={sig[field] || ''}
                    onChange={(e) => setSig({ ...sig, [field]: e.target.value })}
                    className="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg"
                  />
                </div>
              ))}
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs whitespace-pre-wrap text-slate-700">
              {sigPreview || '(Signature preview)'}
            </div>
          </div>
        )}
      </div>

      {/* Per-Category Response Modes */}
      <div className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-3">
        <div>
          <h3 className="text-sm font-semibold">Category Response Modes</h3>
          <p className="text-xs text-slate-500">
            Choose whether each category uses Draft Only, Human Approval Required, Automatic Low-Risk Reply, or Automatic Acknowledgement. Sensitive topics always require human approval.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {(toneMeta.categories || []).map((cat) => {
            const modes = config.category_response_modes || {};
            return (
              <div
                key={cat}
                className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-50 border border-slate-200"
              >
                <span className="font-medium text-slate-700 truncate">{cat}</span>
                <select
                  value={modes[cat] || 'Draft Only'}
                  onChange={(e) =>
                    setConfig({
                      ...config,
                      category_response_modes: { ...modes, [cat]: e.target.value },
                    })
                  }
                  className="px-2 py-1 rounded border border-slate-200 bg-white text-xs"
                >
                  {(toneMeta.response_modes || []).map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </div>
            );
          })}
        </div>
      </div>

      {/* Safety Rate Limits & Working Hours */}
      <div className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex items-center gap-2">
          <Shield className="w-4 h-4 text-emerald-600" />
          <h3 className="text-sm font-semibold">Automatic Reply Safety Limits</h3>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div>
            <label className="block text-slate-500 mb-1">Max Auto-Replies / Hour</label>
            <input
              type="number"
              value={config.max_auto_replies_per_hour}
              onChange={(e) =>
                setConfig({ ...config, max_auto_replies_per_hour: Number(e.target.value) })
              }
              className="w-full px-3 py-1.5 border border-slate-200 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Max Auto-Replies / Day</label>
            <input
              type="number"
              value={config.max_auto_replies_per_day}
              onChange={(e) =>
                setConfig({ ...config, max_auto_replies_per_day: Number(e.target.value) })
              }
              className="w-full px-3 py-1.5 border border-slate-200 rounded-lg"
            />
          </div>
          <label className="flex items-center gap-2 pt-5">
            <input
              type="checkbox"
              checked={!!config.working_hours_only}
              onChange={(e) => setConfig({ ...config, working_hours_only: e.target.checked })}
            />
            Working Hours Only ({config.working_hours_start}–{config.working_hours_end})
          </label>
          <label className="flex items-center gap-2 pt-5">
            <input
              type="checkbox"
              checked={!!config.reply_on_weekends}
              onChange={(e) => setConfig({ ...config, reply_on_weekends: e.target.checked })}
            />
            Allow Weekend Auto-Replies
          </label>
        </div>
      </div>
    </div>
  );
}
