import React, { useEffect, useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import {
  accountsApi,
  authApi,
  safetyApi,
  sessionAuth,
  usersApi,
} from './api/client';
import Layout from './components/Layout';
import { UIProvider } from './components/UIModals';
import ActiveAgents from './pages/ActiveAgents';
import AgentActivity from './pages/AgentActivity';
import AgentConfig from './pages/AgentConfig';
import AgentConsole from './pages/AgentConsole';
import AutomationRules from './pages/AutomationRules';
import Dashboard from './pages/Dashboard';
import Drafts from './pages/Drafts';
import EmailAccounts from './pages/EmailAccounts';
import EmailsAnalyzed from './pages/EmailsAnalyzed';
import FailedResponses from './pages/FailedResponses';
import Inbox from './pages/Inbox';
import KnowledgeBase from './pages/KnowledgeBase';
import Login from './pages/Login';
import SentEmails from './pages/SentEmails';
import Settings from './pages/Settings';

export default function App() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [authStatus, setAuthStatus] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [selectedAccountId, setSelectedAccountId] = useState(null);
  const [globalSafety, setGlobalSafety] = useState(null);
  const [theme, setTheme] = useState(() => localStorage.getItem('ui_theme') || 'dark');
  const [refreshTick, setRefreshTick] = useState(0);

  const triggerSync = () => setRefreshTick((t) => t + 1);

  const loadWorkspaceData = async () => {
    try {
      const [statusData, accList, safetyData] = await Promise.all([
        authApi.getStatus(),
        accountsApi.list(),
        safetyApi.getGlobal(),
      ]);
      setAuthStatus(statusData);
      setAccounts(accList);
      setGlobalSafety(safetyData);
      const savedLocal = localStorage.getItem('ui_theme');
      const resolvedTheme = savedLocal || safetyData?.theme || 'dark';
      setTheme(resolvedTheme);
    } catch {
      // Ignore transient errors
    }
  };

  useEffect(() => {
    const token = sessionAuth.getToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    usersApi
      .me()
      .then((u) => {
        setUser(u);
        return loadWorkspaceData();
      })
      .catch(() => {
        sessionAuth.clearToken();
        setUser(null);
      })
      .finally(() => setCheckingAuth(false));
  }, []);

  if (checkingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-500 text-sm">
        Loading workspace...
      </div>
    );
  }

  const handleToggleTheme = async () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    localStorage.setItem('ui_theme', next);
    try {
      await safetyApi.updateTheme(next);
    } catch {
      // Keep local theme even if backend sync fails
    }
  };

  if (!user) {
    return (
      <Login
        theme={theme}
        onToggleTheme={handleToggleTheme}
        onAuthenticated={(u) => {
          setUser(u);
          loadWorkspaceData();
        }}
      />
    );
  }

  return (
    <MotionConfig reducedMotion="user">
    <UIProvider theme={theme}>
      <BrowserRouter>
      <Layout
        authStatus={authStatus}
        accounts={accounts}
        selectedAccountId={selectedAccountId}
        onSelectAccount={setSelectedAccountId}
        globalSafety={globalSafety}
        onEmergencyStop={async () => {
          const s = await safetyApi.emergencyStop();
          setGlobalSafety((prev) => ({ ...prev, ...s }));
          await loadWorkspaceData();
        }}
        onResumeAll={async () => {
          const s = await safetyApi.resumeAll();
          setGlobalSafety((prev) => ({ ...prev, ...s }));
          await loadWorkspaceData();
        }}
        theme={theme}
        onToggleTheme={handleToggleTheme}
        user={user}
        onLogout={() => {
          sessionAuth.clearToken();
          setUser(null);
        }}
      >
        <Routes>
          <Route path="/" element={<Dashboard selectedAccountId={selectedAccountId} refreshTick={refreshTick} theme={theme} />} />
          <Route
            path="/accounts"
            element={<EmailAccounts accounts={accounts} onRefresh={loadWorkspaceData} />}
          />
          <Route path="/inbox" element={<Inbox selectedAccountId={selectedAccountId} onMutate={triggerSync} />} />
          <Route path="/analyzed" element={<EmailsAnalyzed selectedAccountId={selectedAccountId} />} />
          <Route path="/failed-responses" element={<FailedResponses selectedAccountId={selectedAccountId} onMutate={triggerSync} />} />
          <Route path="/agents" element={<ActiveAgents selectedAccountId={selectedAccountId} onMutate={loadWorkspaceData} />} />
          <Route path="/agent" element={<AgentConsole selectedAccountId={selectedAccountId} />} />
          <Route
            path="/agent-config"
            element={<AgentConfig accounts={accounts} selectedAccountId={selectedAccountId} />}
          />
          <Route
            path="/rules"
            element={<AutomationRules accounts={accounts} selectedAccountId={selectedAccountId} />}
          />
          <Route path="/drafts" element={<Drafts accounts={accounts} selectedAccountId={selectedAccountId} onMutate={triggerSync} />} />
          <Route
            path="/approvals"
            element={<Drafts initialFilter="pending_approval" accounts={accounts} selectedAccountId={selectedAccountId} onMutate={triggerSync} />}
          />
          <Route
            path="/sent"
            element={<SentEmails selectedAccountId={selectedAccountId} />}
          />
          <Route
            path="/knowledge-base"
            element={<KnowledgeBase selectedAccountId={selectedAccountId} />}
          />
          <Route
            path="/activity"
            element={<AgentActivity selectedAccountId={selectedAccountId} />}
          />
          <Route
            path="/settings"
            element={<Settings authStatus={authStatus} onRefreshStatus={loadWorkspaceData} />}
          />
        </Routes>
      </Layout>
    </BrowserRouter>
    </UIProvider>
    </MotionConfig>
  );
}
