import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Mail, Moon, Sun } from 'lucide-react';
import { sessionAuth, usersApi } from '../api/client';

export default function Login({ onAuthenticated, theme = 'dark', onToggleTheme }) {
  const isDark = theme !== 'light';
  const [mode, setMode] = useState('login'); // login | register
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [keepSignedIn, setKeepSignedIn] = useState(false);
  const [infoMessage, setInfoMessage] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    setInfoMessage('');
    try {
      const data =
        mode === 'login'
          ? await usersApi.login({ email, password })
          : await usersApi.register({ email, full_name: fullName, password });
      sessionAuth.setToken(data.access_token);
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.response?.data?.detail || 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleTapToFill = () => {
    if (!import.meta.env.DEV) return;
    setMode('login');
    setEmail('admin@novaflow.io');
    setPassword('DemoPass123!');
    setError('');
    setInfoMessage('');
  };

  const primaryGradient = isDark
    ? 'linear-gradient(90deg, #22D3EE 0%, #A78BFA 100%)'
    : 'linear-gradient(90deg, #5B21B6 0%, #8B5CF6 100%)';

  const inputClasses = isDark
    ? 'w-full px-3.5 py-2.5 rounded-xl bg-[#0F172A]/90 border border-cyan-400/20 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400/50 transition'
    : 'w-full px-3.5 py-2.5 rounded-xl bg-violet-50/40 border border-violet-200 text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:border-violet-600 focus:ring-1 focus:ring-violet-400/50 transition';

  return (
    <div
      className={`min-h-screen relative overflow-hidden flex items-center justify-center p-4 transition-colors duration-300 ${
        isDark ? 'text-white' : 'text-slate-900'
      }`}
      style={
        isDark
          ? {
              backgroundColor: '#050912',
              backgroundImage:
                'linear-gradient(to right, rgba(34, 211, 238, 0.06) 1px, transparent 1px), linear-gradient(to bottom, rgba(34, 211, 238, 0.06) 1px, transparent 1px)',
              backgroundSize: '36px 36px',
            }
          : {
              backgroundColor: '#F8F7FF',
              backgroundImage:
                'linear-gradient(to right, rgba(91, 33, 182, 0.06) 1px, transparent 1px), linear-gradient(to bottom, rgba(91, 33, 182, 0.06) 1px, transparent 1px)',
              backgroundSize: '36px 36px',
            }
      }
    >
      {/* Top-right Theme Toggle */}
      {onToggleTheme && (
        <button
          type="button"
          onClick={onToggleTheme}
          title={isDark ? 'Switch to Light Huckleberry Mode' : 'Switch to Dark Cyan Mode'}
          className={`fixed top-5 right-5 z-20 p-2.5 rounded-xl border backdrop-blur-md transition-all cursor-pointer ${
            isDark
              ? 'bg-[#0B101D]/80 border-cyan-400/25 text-amber-300 hover:border-cyan-400/60 hover:bg-cyan-400/10'
              : 'bg-white/90 border-violet-200 text-violet-700 shadow-sm hover:border-violet-400 hover:bg-violet-50'
          }`}
        >
          {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>
      )}

      {/* Subtle ambient glow behind card */}
      <div
        className={`pointer-events-none absolute w-[460px] h-[460px] rounded-full blur-[110px] ${
          isDark ? 'opacity-20' : 'opacity-25'
        }`}
        style={{
          background: isDark
            ? 'radial-gradient(circle, #22D3EE 0%, #8B5CF6 50%, #EC4899 100%)'
            : 'radial-gradient(circle, #8B5CF6 0%, #5B21B6 55%, #4F46E5 100%)',
        }}
      />

      {/* Bottom-left decorative terminal status */}
      <div className="hidden sm:block fixed bottom-6 left-6 font-mono text-xs leading-6 pointer-events-none select-none opacity-80">
        <div>
          <span className={isDark ? 'text-cyan-400' : 'text-violet-700'}>$ agent.status</span>{' '}
          <span className={isDark ? 'text-slate-500' : 'text-slate-400'}>→</span>{' '}
          <span className={isDark ? 'text-violet-400' : 'text-purple-600'}>online</span>
        </div>
        <div>
          <span className={isDark ? 'text-cyan-400' : 'text-violet-700'}>$ inbox.sync</span>{' '}
          <span className={isDark ? 'text-slate-500' : 'text-slate-400'}>→</span>{' '}
          <span className={isDark ? 'text-emerald-400' : 'text-emerald-600'}>ready</span>
        </div>
        <div>
          <span className={isDark ? 'text-cyan-400' : 'text-violet-700'}>$ approvals.queue</span>{' '}
          <span className={isDark ? 'text-slate-500' : 'text-slate-400'}>→</span>{' '}
          <span className={isDark ? 'text-cyan-300' : 'text-indigo-600'}>protected</span>
        </div>
      </div>

      {/* Gradient-bordered Login Card */}
      <motion.div
        initial={{ opacity: 0, y: 14, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.25 }}
        className={`relative z-10 w-full max-w-[430px] rounded-3xl p-[1.5px] ${
          isDark
            ? 'shadow-[0_24px_80px_rgba(0,0,0,0.75)]'
            : 'shadow-[0_20px_60px_rgba(91,33,182,0.18)]'
        }`}
        style={{
          background: isDark
            ? 'linear-gradient(135deg, rgba(168,85,247,0.75) 0%, rgba(236,72,153,0.8) 45%, rgba(34,211,238,0.85) 100%)'
            : 'linear-gradient(135deg, rgba(91,33,182,0.85) 0%, rgba(139,92,246,0.9) 50%, rgba(79,70,229,0.75) 100%)',
        }}
      >
        <div
          className={`rounded-[22px] backdrop-blur-xl px-7 py-7 space-y-5 ${
            isDark ? 'bg-[#0B101D]/95' : 'bg-white/95'
          }`}
        >
          {/* Header */}
          <div className="flex items-center gap-3.5">
            <div
              className={`w-11 h-11 rounded-xl flex items-center justify-center shrink-0 ${
                isDark
                  ? 'text-white shadow-[0_0_24px_rgba(34,211,238,0.4)]'
                  : 'text-white shadow-[0_8px_20px_rgba(91,33,182,0.35)]'
              }`}
              style={{
                background: isDark
                  ? 'linear-gradient(135deg, #22D3EE 0%, #818CF8 100%)'
                  : 'linear-gradient(135deg, #5B21B6 0%, #8B5CF6 100%)',
              }}
            >
              <Mail className="w-5 h-5" />
            </div>
            <div>
              <h1 className={`text-lg font-bold tracking-tight ${isDark ? 'text-white' : 'text-slate-900'}`}>
                AI Email Agent
              </h1>
              <p className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                Autonomous Email Management &amp; Human Approval
              </p>
            </div>
          </div>

          {/* Mode Tabs */}
          <div
            className={`grid grid-cols-2 rounded-xl border p-1 text-xs font-semibold ${
              isDark
                ? 'bg-[#0F172A] border-cyan-400/20'
                : 'bg-violet-50/70 border-violet-200/80'
            }`}
          >
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError('');
                setInfoMessage('');
              }}
              className={`py-2 rounded-lg transition-all cursor-pointer ${
                mode === 'login'
                  ? isDark
                    ? 'text-slate-950 shadow-[0_0_18px_rgba(34,211,238,0.35)]'
                    : 'text-white shadow-[0_6px_16px_rgba(91,33,182,0.3)]'
                  : isDark
                  ? 'text-slate-400 hover:text-slate-200'
                  : 'text-slate-500 hover:text-violet-700'
              }`}
              style={mode === 'login' ? { background: primaryGradient } : undefined}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setError('');
                setInfoMessage('');
              }}
              className={`py-2 rounded-lg transition-all cursor-pointer ${
                mode === 'register'
                  ? isDark
                    ? 'text-slate-950 shadow-[0_0_18px_rgba(34,211,238,0.35)]'
                    : 'text-white shadow-[0_6px_16px_rgba(91,33,182,0.3)]'
                  : isDark
                  ? 'text-slate-400 hover:text-slate-200'
                  : 'text-slate-500 hover:text-violet-700'
              }`}
              style={mode === 'register' ? { background: primaryGradient } : undefined}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div
              className={`p-3 rounded-xl border text-xs ${
                isDark
                  ? 'bg-rose-500/15 border-rose-500/35 text-rose-300'
                  : 'bg-rose-50 border-rose-200 text-rose-700'
              }`}
            >
              {error}
            </div>
          )}

          {infoMessage && (
            <div
              className={`p-3 rounded-xl border text-xs ${
                isDark
                  ? 'bg-cyan-500/15 border-cyan-500/30 text-cyan-200'
                  : 'bg-violet-50 border-violet-200 text-violet-800'
              }`}
            >
              {infoMessage}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className={`block text-xs font-medium mb-1.5 ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Jane Doe"
                  className={inputClasses}
                />
              </div>
            )}

            <div>
              <label className={`block text-xs font-medium mb-1.5 ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
                Email Address
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className={inputClasses}
              />
            </div>

            <div>
              <label className={`block text-xs font-medium mb-1.5 ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
                Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••"
                  className={`${inputClasses} pr-14`}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className={`absolute right-3.5 top-2.5 text-xs font-medium transition cursor-pointer ${
                    isDark ? 'text-slate-400 hover:text-cyan-300' : 'text-slate-500 hover:text-violet-700'
                  }`}
                >
                  {showPassword ? 'Hide' : 'Show'}
                </button>
              </div>
            </div>

            {mode === 'login' && (
              <div className="flex items-center justify-between text-xs pt-0.5">
                <label
                  className={`flex items-center gap-2 cursor-pointer select-none ${
                    isDark ? 'text-slate-400' : 'text-slate-600'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={keepSignedIn}
                    onChange={(e) => setKeepSignedIn(e.target.checked)}
                    className={`rounded ${
                      isDark
                        ? 'border-slate-600 bg-slate-800 text-cyan-400 focus:ring-cyan-400'
                        : 'border-violet-300 bg-white text-violet-700 focus:ring-violet-500'
                    }`}
                  />
                  <span>Keep me signed in</span>
                </label>
                <button
                  type="button"
                  onClick={() =>
                    setInfoMessage(
                      'For local workspaces, use the default demo credentials below or register a new account.'
                    )
                  }
                  className={`font-semibold transition cursor-pointer ${
                    isDark ? 'text-cyan-400 hover:text-cyan-300' : 'text-violet-700 hover:text-violet-600'
                  }`}
                >
                  Forgot password?
                </button>
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className={`w-full py-2.5 rounded-xl text-sm font-semibold hover:brightness-105 active:scale-[0.99] transition disabled:opacity-60 cursor-pointer ${
                isDark
                  ? 'text-slate-950 shadow-[0_0_24px_rgba(34,211,238,0.3)]'
                  : 'text-white shadow-[0_8px_24px_rgba(91,33,182,0.32)]'
              }`}
              style={{ background: primaryGradient }}
            >
              {busy
                ? 'Authenticating...'
                : mode === 'login'
                ? 'Sign In'
                : 'Create Account'}
            </button>
          </form>

          {/* Dashed Demo Workspace Box (local dev only) */}
          {import.meta.env.DEV && (
            <div
              className={`rounded-xl border border-dashed px-4 py-3 text-xs space-y-1 ${
                isDark
                  ? 'border-cyan-400/25 bg-[#080D1A]/75'
                  : 'border-violet-300 bg-violet-50/50'
              }`}
            >
              <div className={isDark ? 'text-slate-400' : 'text-slate-500'}>
                Default local demo workspace:
              </div>
              <div className="flex flex-wrap items-center gap-1.5 font-mono">
                <span className={isDark ? 'text-white' : 'text-slate-900 font-medium'}>
                  admin@novaflow.io
                </span>
                <span className={isDark ? 'text-slate-500' : 'text-slate-400'}>/</span>
                <span className={isDark ? 'text-white' : 'text-slate-900 font-medium'}>
                  DemoPass123!
                </span>
                <button
                  type="button"
                  onClick={handleTapToFill}
                  className={`font-semibold transition cursor-pointer ${
                    isDark ? 'text-cyan-400 hover:text-cyan-300' : 'text-violet-700 hover:text-violet-600'
                  }`}
                >
                  · tap to fill
                </button>
              </div>
            </div>
          )}
        </div>
      </motion.div>
    </div>
  );
}
