import React, { useState } from 'react';
import { CheckCircle2, Database, KeyRound, Mail, Unplug } from 'lucide-react';
import { authApi } from '../api/client';

export default function Settings({ authStatus, onRefreshStatus }) {
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  const handleConnectGoogle = async () => {
    setBusy(true);
    setMessage('');
    try {
      const data = await authApi.getGoogleLoginUrl();
      window.location.href = data.auth_url;
    } catch (err) {
      setMessage(
        err.response?.data?.detail ||
          'Google OAuth 2.0 is not configured in backend/.env.'
      );
      setBusy(false);
    }
  };

  const handleDisconnect = async () => {
    setBusy(true);
    setMessage('');
    try {
      await authApi.disconnectGoogle();
      setMessage('Google account disconnected.');
      await onRefreshStatus();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">
          Settings & Integrations
        </h2>
        <p className="text-sm text-slate-500">
          Manage Gmail OAuth 2.0, Gemini LLM configuration, and database setup
        </p>
      </div>

      {message && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">
          {message}
        </div>
      )}

      {/* Gmail OAuth Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-indigo-50 text-indigo-600">
              <Mail className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Gmail Integration (Google OAuth 2.0)
              </h3>
              <p className="text-xs text-slate-500">
                Active mode: <span className="font-mono">{authStatus?.email_provider_mode || 'mock'}</span>
              </p>
            </div>
          </div>

          {authStatus?.connected ? (
            <button
              onClick={handleDisconnect}
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-rose-200 bg-rose-50 text-rose-700 text-xs font-medium hover:bg-rose-100"
            >
              <Unplug className="w-4 h-4" />
              Disconnect
            </button>
          ) : (
            <button
              onClick={handleConnectGoogle}
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
            >
              Connect Gmail OAuth
            </button>
          )}
        </div>

        <div className="text-xs text-slate-600 bg-slate-50 rounded-lg p-3.5 border border-slate-200 space-y-1">
          <p>
            <span className="font-semibold">Status:</span>{' '}
            {authStatus?.connected
              ? `Connected as ${authStatus.account_email}`
              : 'Using local Mock Gmail dataset (works offline out-of-the-box).'}
          </p>
          <p>
            <span className="font-semibold">OAuth Credentials:</span>{' '}
            {authStatus?.oauth_configured
              ? 'Configured in backend/.env'
              : 'Not set (add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to enable real Gmail)'}
          </p>
        </div>
      </div>

      {/* Gemini LLM Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs space-y-3">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-violet-50 text-violet-600">
            <KeyRound className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              LLM Provider ({authStatus?.llm_provider || 'gemini'})
            </h3>
            <p className="text-xs text-slate-500">
              {authStatus?.llm_provider === 'ollama' ? (
                <>Ollama Model: <span className="font-mono">{authStatus?.ollama_model}</span></>
              ) : authStatus?.llm_provider === 'mock' ? (
                <>Offline Mock LLM Mode (zero API quota consumed)</>
              ) : (
                <>Gemini Model: <span className="font-mono">{authStatus?.gemini_model || 'Not set'}</span></>
              )}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <CheckCircle2
            className={`w-4 h-4 ${
              authStatus?.gemini_configured ? 'text-emerald-600' : 'text-rose-500'
            }`}
          />
          <span>
            {authStatus?.gemini_configured
              ? 'GEMINI_API_KEY is configured and ready for tool calling.'
              : 'GEMINI_API_KEY is missing. Add it to backend/.env to run the LangChain agent.'}
          </span>
        </div>
      </div>

      {/* Database Migration Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs space-y-2">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-emerald-50 text-emerald-600">
            <Database className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Database Architecture (SQLite → MySQL Ready)
            </h3>
            <p className="text-xs text-slate-500">
              SQLAlchemy ORM with portable column types
            </p>
          </div>
        </div>
        <p className="text-xs text-slate-600 leading-relaxed">
          Currently running on local SQLite (<code className="bg-slate-100 px-1 rounded">email_agent.db</code>). To migrate to MySQL later, install <code className="bg-slate-100 px-1 rounded">pymysql</code> and update <code className="bg-slate-100 px-1 rounded">DATABASE_URL=mysql+pymysql://user:pass@host:3306/email_agent</code> in <code className="bg-slate-100 px-1 rounded">backend/.env</code>.
        </p>
      </div>
    </div>
  );
}
