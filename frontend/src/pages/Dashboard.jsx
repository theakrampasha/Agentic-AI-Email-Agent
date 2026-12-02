import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  Clock,
  Mail,
  MailOpen,
  RefreshCw,
  Send,
  Sparkles,
  Users,
  XOctagon,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { dashboardApi } from '../api/client';

const DARK_PIE_COLORS = ['#22D3EE', '#A78BFA', '#00E89D', '#FF287C'];
const LIGHT_PIE_COLORS = ['#5B21B6', '#8B5CF6', '#4F46E5', '#10B981'];

export default function Dashboard({ selectedAccountId, refreshTick = 0, theme = 'dark' }) {
  const isDark = theme !== 'light';
  const navigate = useNavigate();
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = async (silent = false) => {
    if (!silent) setLoading(true);
    setError('');
    try {
      const data = await dashboardApi.getSummary(selectedAccountId || undefined);
      setSummary(data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load dashboard metrics.');
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [selectedAccountId, refreshTick]);

  useEffect(() => {
    const timer = setInterval(() => loadDashboard(true), 20000);
    return () => clearInterval(timer);
  }, [selectedAccountId]);

  const kpis = summary
    ? [
        { label: 'Connected Accounts', value: summary.connected_accounts, icon: Users, color: isDark ? 'text-cyan-300 bg-cyan-400/15 border border-cyan-400/30' : 'text-violet-700 bg-violet-100', to: '/accounts' },
        { label: 'Total Emails', value: summary.total_emails, icon: Mail, color: isDark ? 'text-violet-300 bg-violet-400/15 border border-violet-400/30' : 'text-indigo-700 bg-indigo-100', to: '/inbox' },
        { label: 'Unread Emails', value: summary.unread_emails, icon: MailOpen, color: isDark ? 'text-sky-300 bg-sky-400/15 border border-sky-400/30' : 'text-blue-700 bg-blue-100', to: '/inbox?unread=true' },
        { label: 'Emails Analyzed', value: summary.emails_analyzed, icon: Sparkles, color: isDark ? 'text-indigo-300 bg-indigo-400/15 border border-indigo-400/30' : 'text-violet-700 bg-violet-100', to: '/analyzed' },
        { label: 'AI Replies', value: summary.ai_generated_responses, icon: Bot, color: isDark ? 'text-cyan-300 bg-cyan-400/15 border border-cyan-400/30' : 'text-purple-700 bg-purple-100', to: '/drafts' },
        { label: 'Auto-Replied', value: summary.auto_replied_emails, icon: Zap, color: isDark ? 'text-emerald-300 bg-emerald-400/15 border border-emerald-400/30' : 'text-emerald-700 bg-emerald-100', to: '/sent?mode=auto_rule' },
        { label: 'Pending Approvals', value: summary.pending_approvals, icon: Clock, color: isDark ? 'text-amber-300 bg-amber-400/15 border border-amber-400/30' : 'text-amber-700 bg-amber-100', to: '/approvals' },
        { label: 'Failed Responses', value: summary.failed_responses, icon: XOctagon, color: isDark ? 'text-rose-300 bg-rose-400/15 border border-rose-400/30' : 'text-rose-700 bg-rose-100', to: '/failed-responses' },
        { label: 'Active Agents', value: summary.active_agents, icon: AlertTriangle, color: isDark ? 'text-teal-300 bg-teal-400/15 border border-teal-400/30' : 'text-teal-700 bg-teal-100', to: '/agents' },
      ]
    : [];

  const statusInfo = summary?.agent_status_summary || {};
  const pieColors = isDark ? DARK_PIE_COLORS : LIGHT_PIE_COLORS;

  const tooltipStyle = isDark
    ? {
        backgroundColor: '#0B101D',
        border: '1px solid rgba(34,211,238,0.28)',
        borderRadius: '12px',
        color: '#F8FAFC',
        fontSize: '12px',
      }
    : undefined;

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header matching Login Cyber-Card Accent */}
      <div
        className={`rounded-2xl border p-5 flex flex-wrap items-center justify-between gap-4 ${
          isDark
            ? 'bg-[#0B101D]/90 border-cyan-400/20 shadow-[0_12px_40px_rgba(0,0,0,0.45)]'
            : 'bg-white border-slate-200 shadow-xs'
        }`}
      >
        <div className="flex items-center gap-3.5">
          <span
            className="w-1.5 h-9 rounded-full"
            style={{
              background: isDark
                ? 'linear-gradient(180deg, #22D3EE 0%, #A78BFA 100%)'
                : 'linear-gradient(180deg, #5B21B6 0%, #8B5CF6 100%)',
            }}
          />
          <div>
            <h2 className="text-2xl font-bold tracking-tight">Dashboard</h2>
            <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
              Autonomous email monitoring, AI triage, and human-in-the-loop approvals
            </p>
          </div>
        </div>
        <button
          onClick={() => loadDashboard()}
          disabled={loading}
          className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
            isDark
              ? 'text-slate-950 shadow-[0_0_20px_rgba(34,211,238,0.3)] hover:brightness-105'
              : 'text-white shadow-[0_4px_14px_rgba(91,33,182,0.32)] hover:brightness-105'
          }`}
          style={{
            background: isDark
              ? 'linear-gradient(90deg, #22D3EE 0%, #A78BFA 100%)'
              : 'linear-gradient(90deg, #5B21B6 0%, #8B5CF6 100%)',
          }}
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/15 border border-rose-500/35 text-rose-400 text-sm">
          {error}
        </div>
      )}

      {/* 9 Interactive Clickable KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
        {kpis.map(({ label, value, icon: Icon, color, to }, idx) => (
          <motion.button
            key={label}
            type="button"
            onClick={() => navigate(to)}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            whileHover={{ y: -2, scale: 1.01 }}
            whileTap={{ scale: 0.98 }}
            transition={{ delay: idx * 0.025 }}
            aria-label={`${label}: ${value}. Click to view details`}
            className={`group w-full text-left rounded-2xl border p-4 cursor-pointer transition-all focus:outline-none ${
              isDark
                ? 'bg-[#0B101D]/90 border-cyan-400/20 hover:border-cyan-400/60 hover:shadow-[0_0_24px_rgba(34,211,238,0.18)] text-white focus:ring-2 focus:ring-cyan-400'
                : 'bg-white border-slate-200 hover:border-violet-400/70 hover:shadow-md text-slate-900 focus:ring-2 focus:ring-violet-500'
            }`}
          >
            <div className="flex items-center justify-between mb-2.5">
              <span
                className={`text-xs font-medium transition-colors ${
                  isDark
                    ? 'text-slate-400 group-hover:text-cyan-300'
                    : 'text-slate-500 group-hover:text-violet-700'
                }`}
              >
                {label}
              </span>
              <div className={`p-2 rounded-xl ${color}`}>
                <Icon className="w-4 h-4" />
              </div>
            </div>
            <div className="flex items-end justify-between">
              <div className="text-2xl font-bold">{value}</div>
              <span
                className={`inline-flex items-center gap-1 text-[11px] font-medium transition-colors ${
                  isDark
                    ? 'text-slate-400 group-hover:text-cyan-300'
                    : 'text-slate-400 group-hover:text-violet-700'
                }`}
              >
                View <ArrowRight className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" />
              </span>
            </div>
          </motion.button>
        ))}
      </div>

      {/* AI Agent Status Strip */}
      <div
        className={`rounded-2xl border p-4 flex flex-wrap items-center justify-between gap-4 text-xs ${
          isDark ? 'bg-[#0B101D]/90 border-cyan-400/20 text-white' : 'bg-white border-slate-200 text-slate-900'
        }`}
      >
        <div className="flex items-center gap-4 flex-wrap">
          <span className="font-semibold text-sm flex items-center gap-1.5">
            <Bot className={`w-4 h-4 ${isDark ? 'text-cyan-400' : 'text-violet-700'}`} /> AI Agent Status
          </span>
          <span className="px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 font-medium">
            Active: {statusInfo.active || 0}
          </span>
          <span className="px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-400 border border-amber-500/30 font-medium">
            Paused: {statusInfo.paused || 0}
          </span>
          <span className="px-2.5 py-1 rounded-full bg-slate-500/15 text-slate-400 border border-slate-500/30 font-medium">
            Offline: {statusInfo.offline || 0}
          </span>
        </div>
        <div className={`flex items-center gap-4 ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
          <span>
            Status: <strong className={`${isDark ? 'text-cyan-300' : 'text-slate-800'} uppercase`}>{statusInfo.processing_status || 'idle'}</strong>
          </span>
          <span>
            Last Run: {statusInfo.last_execution ? new Date(statusInfo.last_execution).toLocaleTimeString() : '—'}
          </span>
          <span>
            Next Run: {statusInfo.next_execution ? new Date(statusInfo.next_execution).toLocaleTimeString() : '—'}
          </span>
        </div>
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div
          className={`rounded-2xl border p-5 ${
            isDark ? 'bg-[#0B101D]/90 border-cyan-400/20' : 'bg-white border-slate-200 shadow-xs'
          }`}
        >
          <h3 className="text-sm font-semibold mb-1">Email Categories</h3>
          <p className={`text-xs mb-4 ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
            AI-classified incoming email categories
          </p>
          <div className="h-60">
            {summary?.category_distribution?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={summary.category_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke={isDark ? 'rgba(34,211,238,0.1)' : '#e2e8f0'} />
                  <XAxis dataKey="category" tick={{ fontSize: 11, fill: isDark ? '#94A3B8' : '#64748b' }} interval={0} angle={-15} textAnchor="end" height={55} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: isDark ? '#94A3B8' : '#64748b' }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="count" fill={isDark ? '#22D3EE' : '#5B21B6'} radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-slate-400">
                Analyze emails to populate category analytics.
              </div>
            )}
          </div>
        </div>

        <div
          className={`rounded-2xl border p-5 ${
            isDark ? 'bg-[#0B101D]/90 border-cyan-400/20' : 'bg-white border-slate-200 shadow-xs'
          }`}
        >
          <h3 className="text-sm font-semibold mb-1">Daily Email Activity</h3>
          <p className={`text-xs mb-4 ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
            Received, AI-drafted, and sent volume
          </p>
          <div className="h-60">
            {summary?.email_activity?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={summary.email_activity}>
                  <CartesianGrid strokeDasharray="3 3" stroke={isDark ? 'rgba(34,211,238,0.1)' : '#e2e8f0'} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: isDark ? '#94A3B8' : '#64748b' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: isDark ? '#94A3B8' : '#64748b' }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Area type="monotone" dataKey="received" stroke={isDark ? '#22D3EE' : '#5B21B6'} fill={isDark ? 'rgba(34,211,238,0.2)' : '#ede9fe'} name="Received" />
                  <Area type="monotone" dataKey="drafted" stroke={isDark ? '#A78BFA' : '#8B5CF6'} fill={isDark ? 'rgba(167,139,250,0.2)' : '#f3e8ff'} name="AI Drafted" />
                  <Area type="monotone" dataKey="sent" stroke="#00E89D" fill={isDark ? 'rgba(0,232,157,0.18)' : '#d1fae5'} name="Sent" />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-slate-400">
                No email activity recorded yet.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className={`rounded-2xl border p-5 ${isDark ? 'bg-[#0B101D]/90 border-cyan-400/20' : 'bg-white border-slate-200 shadow-xs'}`}>
          <h3 className="text-sm font-semibold mb-3">Priority Distribution</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary?.priority_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke={isDark ? 'rgba(34,211,238,0.1)' : '#e2e8f0'} />
                <XAxis dataKey="priority" tick={{ fontSize: 11, fill: isDark ? '#94A3B8' : '#64748b' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: isDark ? '#94A3B8' : '#64748b' }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar dataKey="count" fill={isDark ? '#A78BFA' : '#8B5CF6'} radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className={`rounded-2xl border p-5 ${isDark ? 'bg-[#0B101D]/90 border-cyan-400/20' : 'bg-white border-slate-200 shadow-xs'}`}>
          <h3 className="text-sm font-semibold mb-3">Automatic vs Manual Responses</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={summary?.auto_vs_manual || []} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={60} label>
                  {(summary?.auto_vs_manual || []).map((_, idx) => (
                    <Cell key={idx} fill={pieColors[idx % pieColors.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className={`rounded-2xl border p-5 ${isDark ? 'bg-[#0B101D]/90 border-cyan-400/20' : 'bg-white border-slate-200 shadow-xs'}`}>
          <h3 className="text-sm font-semibold mb-3">Agent Success vs Failure</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={summary?.agent_success_rate || []} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={60} label>
                  <Cell fill="#00E89D" />
                  <Cell fill="#FF4757" />
                </Pie>
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Agent Activities */}
      <div className={`rounded-2xl border p-5 ${isDark ? 'bg-[#0B101D]/90 border-cyan-400/20' : 'bg-white border-slate-200 shadow-xs'}`}>
        <div className="flex items-center gap-2 mb-4">
          <Send className={`w-4 h-4 ${isDark ? 'text-cyan-400' : 'text-[#FF287C]'}`} />
          <h3 className="text-sm font-semibold">Recent Agent Console Runs</h3>
        </div>
        {summary?.recent_agent_activities?.length ? (
          <div className={`divide-y ${isDark ? 'divide-cyan-400/10' : 'divide-slate-100'}`}>
            {summary.recent_agent_activities.map((run) => (
              <div key={run.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div className="space-y-1">
                  <p className="text-sm font-medium">{run.user_request}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {(run.tool_calls || []).map((tc, i) => (
                      <span
                        key={i}
                        className={`px-2 py-0.5 rounded text-[11px] font-mono ${
                          isDark ? 'bg-cyan-400/10 text-cyan-300' : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {tc.tool_name} ({tc.duration_ms}ms)
                      </span>
                    ))}
                  </div>
                </div>
                <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${run.status === 'completed' ? 'bg-emerald-500/15 text-emerald-400' : 'bg-rose-500/15 text-rose-400'}`}>
                  {run.status}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400 py-4 text-center">No agent runs yet.</p>
        )}
      </div>
    </div>
  );
}
