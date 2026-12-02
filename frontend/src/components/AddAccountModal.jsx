import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { CheckCircle2, ChevronDown, ChevronUp, Eye, EyeOff, Info, Loader2, X, XCircle } from 'lucide-react';
import { accountsApi } from '../api/client';

export default function AddAccountModal({ open, onClose, onSaved }) {
  const [presets, setPresets] = useState({});
  const [gmailGuide, setGmailGuide] = useState([]);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [error, setError] = useState('');

  const [form, setForm] = useState({
    display_name: '',
    provider: 'gmail',
    email_address: '',
    password: '',
    auth_method: 'app_password',
    username: '',
    imap_host: 'imap.gmail.com',
    imap_port: 993,
    imap_security: 'SSL/TLS',
    smtp_host: 'smtp.gmail.com',
    smtp_port: 587,
    smtp_security: 'STARTTLS',
  });

  useEffect(() => {
    if (open) {
      accountsApi.presets().then((data) => {
        setPresets(data.presets || {});
        setGmailGuide(data.gmail_app_password_guide || []);
      });
      setTestResult(null);
      setError('');
    }
  }, [open]);

  const handleProviderChange = (provider) => {
    const p = presets[provider];
    const defaultAuth = p?.supported_auth_methods?.[0] || 'app_password';
    setForm((prev) => ({
      ...prev,
      provider,
      auth_method: defaultAuth,
      imap_host: p?.imap_host || '',
      imap_port: p?.imap_port || 993,
      imap_security: p?.imap_security || 'SSL/TLS',
      smtp_host: p?.smtp_host || '',
      smtp_port: p?.smtp_port || 587,
      smtp_security: p?.smtp_security || 'STARTTLS',
    }));
    setTestResult(null);
    setError('');
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    setError('');
    try {
      const res = await accountsApi.testNew(form);
      setTestResult(res);
    } catch (err) {
      setError(err.response?.data?.detail || 'Connection test failed.');
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      const created = await accountsApi.create(form);
      onSaved(created);
      onClose();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save account.');
    } finally {
      setSaving(false);
    }
  };

  const supportedAuths = presets[form.provider]?.supported_auth_methods || ['app_password'];

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 12 }}
            className="w-full max-w-xl bg-white text-slate-900 rounded-2xl border border-slate-200 shadow-xl overflow-hidden max-h-[90vh] flex flex-col"
          >
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-lg font-bold">Add Email Account</h3>
              <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-100">
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSave} className="p-6 space-y-4 overflow-y-auto">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Account Display Name
                  </label>
                  <input
                    type="text"
                    required
                    value={form.display_name}
                    onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                    placeholder="Work Support Inbox"
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Email Provider
                  </label>
                  <select
                    value={form.provider}
                    onChange={(e) => handleProviderChange(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
                  >
                    <option value="gmail">Gmail</option>
                    <option value="outlook">Outlook / Microsoft 365</option>
                    <option value="yahoo">Yahoo Mail</option>
                    <option value="custom">Custom IMAP/SMTP</option>
                    <option value="mock">Mock Email Server (Testing)</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Email Address
                  </label>
                  <input
                    type="email"
                    required
                    value={form.email_address}
                    onChange={(e) => setForm({ ...form, email_address: e.target.value })}
                    placeholder="you@gmail.com"
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Authentication Method
                  </label>
                  <select
                    value={form.auth_method}
                    onChange={(e) => setForm({ ...form, auth_method: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
                  >
                    {supportedAuths.map((m) => (
                      <option key={m} value={m}>
                        {m === 'app_password'
                          ? 'App Password'
                          : m === 'oauth2'
                          ? 'OAuth 2.0 (Modern Auth)'
                          : 'Mock Auth'}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {form.auth_method === 'app_password' && (
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    App Password
                  </label>
                  <div className="relative">
                    <input
                      type={showPassword ? 'text' : 'password'}
                      required
                      value={form.password}
                      onChange={(e) => setForm({ ...form, password: e.target.value })}
                      placeholder="16-character App Password"
                      className="w-full pl-3 pr-10 py-2 text-sm border border-slate-200 rounded-lg"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600"
                    >
                      {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
              )}

              {form.provider === 'gmail' && form.auth_method === 'app_password' && gmailGuide.length > 0 && (
                <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-xs text-indigo-900 space-y-1">
                  <div className="font-semibold flex items-center gap-1.5">
                    <Info className="w-4 h-4 text-indigo-600" />
                    How to generate a Gmail App Password
                  </div>
                  {gmailGuide.map((step, i) => (
                    <p key={i} className="text-indigo-800">{step}</p>
                  ))}
                </div>
              )}

              {form.provider === 'outlook' && (
                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                  Outlook / Microsoft 365 requires modern OAuth 2.0 authentication. Basic password authentication is disabled by Microsoft.
                </div>
              )}

              {/* Advanced Settings Toggle */}
              <button
                type="button"
                onClick={() => setShowAdvanced(!showAdvanced)}
                className="flex items-center gap-1.5 text-xs font-medium text-indigo-600 hover:text-indigo-700"
              >
                {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                Advanced Connection Settings (IMAP / SMTP)
              </button>

              {showAdvanced && (
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <label className="block font-medium text-slate-600 mb-1">IMAP Host</label>
                    <input
                      type="text"
                      value={form.imap_host}
                      onChange={(e) => setForm({ ...form, imap_host: e.target.value })}
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded bg-white"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-600 mb-1">IMAP Port</label>
                    <input
                      type="number"
                      value={form.imap_port}
                      onChange={(e) => setForm({ ...form, imap_port: Number(e.target.value) })}
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded bg-white"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-600 mb-1">IMAP Security</label>
                    <select
                      value={form.imap_security}
                      onChange={(e) => setForm({ ...form, imap_security: e.target.value })}
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded bg-white"
                    >
                      <option value="SSL/TLS">SSL/TLS</option>
                      <option value="STARTTLS">STARTTLS</option>
                    </select>
                  </div>
                  <div>
                    <label className="block font-medium text-slate-600 mb-1">SMTP Host</label>
                    <input
                      type="text"
                      value={form.smtp_host}
                      onChange={(e) => setForm({ ...form, smtp_host: e.target.value })}
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded bg-white"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-600 mb-1">SMTP Port</label>
                    <input
                      type="number"
                      value={form.smtp_port}
                      onChange={(e) => setForm({ ...form, smtp_port: Number(e.target.value) })}
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded bg-white"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-600 mb-1">SMTP Security</label>
                    <select
                      value={form.smtp_security}
                      onChange={(e) => setForm({ ...form, smtp_security: e.target.value })}
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded bg-white"
                    >
                      <option value="STARTTLS">STARTTLS</option>
                      <option value="SSL/TLS">SSL/TLS</option>
                    </select>
                  </div>
                </div>
              )}

              {testResult && (
                <div
                  className={`p-3 rounded-lg border text-xs flex items-center gap-2 ${
                    testResult.success
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                      : 'bg-rose-50 border-rose-200 text-rose-800'
                  }`}
                >
                  {testResult.success ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 shrink-0" />
                  )}
                  <span>{testResult.message}</span>
                </div>
              )}

              {error && (
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs">
                  {error}
                </div>
              )}

              <div className="pt-2 flex items-center justify-end gap-2.5 border-t border-slate-100">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleTest}
                  disabled={testing}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 text-xs font-medium hover:bg-indigo-100"
                >
                  {testing && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  Test Connection
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
                >
                  {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  Save Account
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
