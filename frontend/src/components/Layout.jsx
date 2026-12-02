import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  Bell,
  BookOpen,
  Bot,
  FileCheck2,
  FileEdit,
  Inbox,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Moon,
  OctagonAlert,
  Send,
  Settings,
  Sliders,
  Sun,
  Users,
  Workflow,
  X,
} from 'lucide-react';
import { NeonRobotIllustration } from './NeonDecorations';
import { useUI } from './UIModals';

export default function Layout({
  children,
  authStatus,
  accounts = [],
  selectedAccountId,
  onSelectAccount,
  globalSafety,
  onEmergencyStop,
  onResumeAll,
  theme,
  onToggleTheme,
  user,
  onLogout,
}) {
  const isDark = theme !== 'light';
  const navigate = useNavigate();
  const { confirm, toast } = useUI();
  const [mobileOpen, setMobileOpen] = useState(false);

  const totalUnread = accounts.reduce((sum, a) => sum + (a.unread_count || 0), 0);
  const totalPending = accounts.reduce((sum, a) => sum + (a.pending_approval_count || 0), 0);

  const navItems = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/accounts', label: 'Email Accounts', icon: Users },
    { to: '/inbox', label: 'Inbox', icon: Inbox, badge: totalUnread },
    { to: '/agent', label: 'AI Agent Console', icon: Bot },
    { to: '/agent-config', label: 'Agent Configuration', icon: Sliders },
    { to: '/rules', label: 'Automation Rules', icon: Workflow },
    { to: '/drafts', label: 'Drafts', icon: FileEdit },
    { to: '/approvals', label: 'Pending Approvals', icon: FileCheck2, badge: totalPending },
    { to: '/sent', label: 'Sent Emails', icon: Send },
    { to: '/knowledge-base', label: 'Knowledge Base', icon: BookOpen },
    { to: '/activity', label: 'Agent Activity', icon: Activity },
    { to: '/settings', label: 'Settings', icon: Settings },
  ];

  const handleEmergencyClick = () => {
    confirm({
      variant: 'danger',
      title: 'Trigger Emergency Stop',
      message:
        'This will immediately pause all AI agents and disable automatic email sending across every connected account.',
      confirmLabel: 'Emergency Stop',
      onConfirm: async () => {
        await onEmergencyStop();
        toast({
          type: 'warning',
          title: 'Emergency Stop Activated',
          message: 'All AI agents are now paused.',
        });
      },
    });
  };

  const handleLogoutClick = () => {
    confirm({
      variant: 'warning',
      title: 'Sign Out',
      message: 'Are you sure you want to sign out of your AI Email Agent session?',
      confirmLabel: 'Sign Out',
      onConfirm: () => onLogout(),
    });
  };

  const llmProvider = authStatus?.llm_provider || 'mock';
  const llmConnected =
    llmProvider === 'mock' ||
    llmProvider === 'ollama' ||
    Boolean(authStatus?.gemini_configured);

  const activeLinkCls = isDark
    ? 'bg-gradient-to-r from-[#22D3EE] to-[#A78BFA] text-slate-950 font-semibold shadow-[0_0_18px_rgba(34,211,238,0.35)]'
    : 'bg-gradient-to-r from-[#5B21B6] to-[#8B5CF6] text-white font-semibold shadow-[0_4px_16px_rgba(91,33,182,0.32)]';

  const inactiveLinkCls = isDark
    ? 'text-slate-400 hover:bg-cyan-400/10 hover:text-white'
    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900';

  const sidebarContent = (
    <div className="flex flex-col h-full justify-between">
      <div className="flex flex-col min-h-0 flex-1">
        <div
          className={`px-5 py-4 border-b flex items-center justify-between shrink-0 ${
            isDark ? 'border-cyan-400/15' : 'border-slate-100'
          }`}
        >
          <div className="flex items-center gap-3">
            <div
              className={`w-9 h-9 rounded-xl flex items-center justify-center ${
                isDark
                  ? 'bg-gradient-to-br from-[#22D3EE] to-[#818CF8] text-white shadow-[0_0_16px_rgba(34,211,238,0.4)]'
                  : 'bg-gradient-to-br from-[#5B21B6] to-[#8B5CF6] text-white shadow-[0_0_16px_rgba(91,33,182,0.38)]'
              }`}
            >
              <Mail className="w-5 h-5" />
            </div>
            <div>
              <h1
                className={`font-bold text-sm tracking-tight leading-tight ${
                  isDark ? 'text-white' : 'text-slate-900'
                }`}
              >
                AI Email Agent
              </h1>
              <p className={`text-[11px] ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                Autonomous SaaS
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:bg-white/10"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="p-3 space-y-1 overflow-y-auto flex-1">
          {navItems.map(({ to, label, icon: Icon, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between gap-2.5 px-3.5 py-2.5 rounded-xl text-xs transition-all ${
                  isActive ? activeLinkCls : inactiveLinkCls
                }`
              }
            >
              <span className="flex items-center gap-3 truncate">
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{label}</span>
              </span>
              {badge > 0 && (
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                    isDark ? 'bg-slate-900/60 text-white' : 'bg-black/15 text-current'
                  }`}
                >
                  {badge}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
      </div>

      {/* Bottom AI Robot & Provider Card */}
      <div
        className={`p-3 border-t shrink-0 ${
          isDark ? 'border-cyan-400/15' : 'border-slate-100'
        }`}
      >
        <div
          className={`rounded-2xl p-3 flex items-center gap-3 border ${
            isDark
              ? 'bg-[#0B101D] border-cyan-400/25 shadow-[0_0_20px_rgba(34,211,238,0.12)]'
              : 'bg-gradient-to-br from-[#1B1524] to-[#140F1D] border-[#FF287C]/30 shadow-[0_0_16px_rgba(255,40,124,0.18)]'
          }`}
        >
          <NeonRobotIllustration active={llmConnected} />
          <div className="min-w-0 flex-1">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-white capitalize truncate">
                {llmProvider} AI
              </span>
              <span
                className={`w-2 h-2 rounded-full ${
                  llmConnected ? 'bg-[#00E89D] animate-pulse' : 'bg-[#FF4757]'
                }`}
              />
            </div>
            <p className="text-[11px] text-slate-300 truncate">
              {llmConnected ? 'Provider Ready' : 'Not Configured'}
            </p>
            <p className="text-[10px] text-slate-400 truncate">
              {accounts.length} account{accounts.length === 1 ? '' : 's'} linked
            </p>
          </div>
        </div>
      </div>
    </div>
  );

  const initials = (user?.full_name || user?.email || 'U')
    .split(/\s+|@/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0].toUpperCase())
    .join('');

  return (
    <div
      className={`flex h-screen overflow-hidden ${
        isDark ? 'theme-dark-cyan' : 'theme-light-pink'
      }`}
    >
      {/* Desktop Sidebar */}
      <aside className="app-sidebar hidden lg:flex w-64 border-r flex-col shrink-0">
        {sidebarContent}
      </aside>

      {/* Mobile Collapsible Sidebar */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 lg:hidden bg-black/60 backdrop-blur-xs flex"
            onClick={(e) => {
              if (e.target === e.currentTarget) setMobileOpen(false);
            }}
          >
            <motion.aside
              initial={{ x: -260 }}
              animate={{ x: 0 }}
              exit={{ x: -260 }}
              transition={{ type: 'spring', damping: 25, stiffness: 260 }}
              className="app-sidebar w-64 border-r h-full"
            >
              {sidebarContent}
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Header */}
        <header className="app-header h-16 border-b px-4 sm:px-6 flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl border border-slate-200 dark:border-cyan-400/20 text-slate-400 hover:text-cyan-400"
              aria-label="Open navigation menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <label
              className={`text-xs font-medium hidden sm:inline ${
                isDark ? 'text-slate-400' : 'text-slate-500'
              }`}
            >
              Active Account:
            </label>
            <select
              value={selectedAccountId || ''}
              onChange={(e) =>
                onSelectAccount(e.target.value ? Number(e.target.value) : null)
              }
              className={`px-3 py-1.5 rounded-xl border text-xs font-medium max-w-[230px] truncate ${
                isDark
                  ? 'bg-[#0B101D] border-cyan-400/25 text-white'
                  : 'bg-slate-50 border-slate-200 text-slate-800'
              }`}
            >
              <option value="">All Connected Accounts</option>
              {accounts.map((acc) => (
                <option key={acc.id} value={acc.id}>
                  {acc.display_name} ({acc.email_address})
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {globalSafety?.emergency_stop ? (
              <button
                onClick={onResumeAll}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#00E89D] text-slate-950 text-xs font-semibold hover:brightness-110 transition"
              >
                Resume Agents
              </button>
            ) : (
              <button
                onClick={handleEmergencyClick}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-semibold hover:brightness-110 transition ${
                  isDark
                    ? 'bg-gradient-to-r from-[#22D3EE] to-[#A78BFA] text-slate-950 shadow-[0_0_18px_rgba(34,211,238,0.35)]'
                    : 'bg-gradient-to-r from-[#4C1D95] to-[#7C3AED] text-white shadow-[0_4px_14px_rgba(91,33,182,0.35)]'
                }`}
              >
                <OctagonAlert className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Emergency Stop</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => navigate('/approvals')}
              title="Pending Approvals"
              className={`relative p-2 rounded-xl border transition ${
                isDark
                  ? 'border-cyan-400/20 hover:bg-cyan-400/10 text-slate-300'
                  : 'border-violet-200 hover:bg-violet-50 text-violet-700'
              }`}
            >
              <Bell className="w-4 h-4" />
              {totalPending > 0 && (
                <span
                  className={`absolute -top-1 -right-1 w-4 h-4 rounded-full text-[10px] font-bold flex items-center justify-center ${
                    isDark ? 'bg-[#22D3EE] text-slate-950' : 'bg-[#6D28D9] text-white'
                  }`}
                >
                  {totalPending}
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={onToggleTheme}
              title={isDark ? 'Switch to Light Huckleberry Mode' : 'Switch to Dark Cyan Mode'}
              className={`p-2 rounded-xl border transition ${
                isDark
                  ? 'border-cyan-400/25 bg-cyan-400/10 text-cyan-300 hover:bg-cyan-400/20'
                  : 'border-violet-200 bg-violet-50 text-[#5B21B6] hover:bg-violet-100'
              }`}
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <div
              className={`flex items-center gap-2 pl-2 border-l ${
                isDark ? 'border-cyan-400/20' : 'border-violet-200'
              }`}
            >
              <div
                className={`w-8 h-8 rounded-full text-xs font-bold flex items-center justify-center shrink-0 ${
                  isDark
                    ? 'bg-gradient-to-br from-[#22D3EE] to-[#A78BFA] text-slate-950'
                    : 'bg-gradient-to-br from-[#5B21B6] to-[#8B5CF6] text-white'
                }`}
              >
                {initials}
              </div>
              <span
                className={`text-xs font-medium hidden md:inline max-w-[140px] truncate ${
                  isDark ? 'text-slate-300' : 'text-slate-700'
                }`}
              >
                {user?.full_name || user?.email}
              </span>
              <button
                onClick={handleLogoutClick}
                title="Sign Out"
                className={`p-2 rounded-xl border transition ${
                  isDark
                    ? 'border-cyan-400/20 hover:bg-cyan-400/10 text-slate-300'
                    : 'border-slate-200 hover:bg-slate-100 text-slate-600'
                }`}
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
