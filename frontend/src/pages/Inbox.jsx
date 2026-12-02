import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  Bot,
  CheckCircle2,
  Mail,
  MailOpen,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  User,
} from 'lucide-react';
import { agentApi, draftsApi, emailsApi } from '../api/client';
import {
  CategoryBadge,
  DraftStatusBadge,
  PriorityBadge,
} from '../components/Badges';
import { useUI } from '../components/UIModals';

const TONES = ['Formal', 'Professional', 'Casual', 'Friendly', 'Welcoming', 'Polite', 'Empathetic', 'Business', 'Concise', 'Enthusiastic', 'Apologetic', 'Custom'];

export default function Inbox({ selectedAccountId = null, onMutate }) {
  const { confirm, toast } = useUI();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [emails, setEmails] = useState([]);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState(null);
  const [search, setSearch] = useState('');
  const [filterMode, setFilterMode] = useState(
    searchParams.get('unread') === 'true' ? 'unread' : 'all'
  );
  const [page, setPage] = useState(1);
  const [tone, setTone] = useState('Professional');
  const [loading, setLoading] = useState(true);
  const [agentBusy, setAgentBusy] = useState(false);
  const [feedback, setFeedback] = useState('');
  const pageSize = 20;

  useEffect(() => {
    if (searchParams.get('unread') === 'true') {
      setFilterMode('unread');
    }
  }, [searchParams]);

  const loadEmails = async (keepSelectedId = null) => {
    setLoading(true);
    try {
      const params = { page, page_size: pageSize };
      if (selectedAccountId) params.account_id = selectedAccountId;
      if (search.trim()) params.search = search.trim();
      if (filterMode === 'unread') params.unread_only = true;
      if (filterMode === 'high') params.priority = 'High';
      const res = await emailsApi.query(params);
      const data = res.items || [];
      setEmails(data);
      setTotal(res.total || data.length);
      const targetId = keepSelectedId || selected?.id;
      if (targetId) {
        const refreshed = data.find((e) => e.id === targetId);
        setSelected(refreshed || data[0] || null);
      } else {
        setSelected(data[0] || null);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEmails();
  }, [filterMode, selectedAccountId, page]);

  const handleSelectEmail = async (email) => {
    setSelected(email);
    setFeedback('');
    if (!email.is_read) {
      await emailsApi.markRead(email.id, true);
      setEmails((prev) =>
        prev.map((item) =>
          item.id === email.id ? { ...item, is_read: true } : item
        )
      );
      onMutate?.();
    }
  };

  const handleToggleRead = async (email) => {
    const nextRead = !email.is_read;
    await emailsApi.markRead(email.id, nextRead);
    setSelected({ ...email, is_read: nextRead });
    setEmails((prev) =>
      prev.map((item) =>
        item.id === email.id ? { ...item, is_read: nextRead } : item
      )
    );
    onMutate?.();
  };

  const handleSync = async () => {
    await emailsApi.sync(selectedAccountId || undefined);
    await loadEmails();
    onMutate?.();
    setFeedback('Inbox synced.');
  };

  const handleRunAgentOnEmail = async () => {
    if (!selected) return;
    setAgentBusy(true);
    setFeedback('');
    try {
      const run = await agentApi.run({
        email_id: selected.id,
        tone,
        prompt: `Analyze email ${selected.id}, check the knowledge base for relevant policies or FAQs, and if a response is required, draft a ${tone} reply and save it for human approval.`,
      });
      if (run.status === 'failed') {
        setFeedback(`Agent error: ${run.error_message}`);
      } else {
        setFeedback(
          `Agent completed using ${run.tool_calls?.length || 0} tool calls.`
        );
      }
      await loadEmails(selected.id);
      onMutate?.();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Failed to run AI agent.');
    } finally {
      setAgentBusy(false);
    }
  };

  const handleApproveDraft = async (draftId) => {
    confirm({
      variant: 'success',
      title: 'Approve Email Response',
      message: 'Approve this AI-generated draft for sending?',
      confirmLabel: 'Approve',
      onConfirm: async () => {
        await draftsApi.approve(draftId);
        toast({ type: 'success', title: 'Draft Approved', message: 'Ready for protected send.' });
        await loadEmails(selected?.id);
        onMutate?.();
      },
    });
  };

  const handleSendDraft = async (draft) => {
    confirm({
      variant: 'confirm',
      title: 'Confirm Email Sending',
      message: 'Are you sure you want to send this approved AI-generated email response?',
      emailPreview: {
        senderAccount: selected?.recipient_email || 'Connected Account',
        recipient: draft.recipient_email,
        subject: draft.subject,
        tone: draft.tone,
        body: draft.body,
      },
      warning: 'This email will be sent directly to the recipient. Please verify the response before proceeding.',
      confirmLabel: 'Send Email',
      confirmIcon: <Send className="w-3.5 h-3.5" />,
      loadingText: 'Sending Email...',
      allowRetry: true,
      errorTitle: 'Email Sending Failed',
      onConfirm: async () => {
        await draftsApi.send(draft.id, {
          recipient_email: draft.recipient_email,
          subject: draft.subject,
          body: draft.body,
        });
        toast({
          type: 'success',
          title: 'Email Sent Successfully',
          message: 'Your approved email response has been sent successfully.',
          duration: 5000,
        });
        await loadEmails(selected?.id);
        onMutate?.();
      },
    });
  };

  return (
    <div className="flex h-full overflow-hidden">
      {/* Left Pane: Email List */}
      <div className="w-96 border-r border-slate-200 bg-white flex flex-col shrink-0">
        <div className="p-4 border-b border-slate-100 space-y-3">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Dashboard
          </button>
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-900">Inbox ({total})</h2>
            <button
              onClick={handleSync}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-slate-100 hover:bg-slate-200 text-slate-700"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Sync
            </button>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadEmails();
            }}
            className="relative"
          >
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search sender, subject..."
              className="w-full pl-9 pr-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </form>

          <div className="flex gap-1.5">
            {[
              { id: 'all', label: 'All' },
              { id: 'unread', label: 'Unread' },
              { id: 'high', label: 'High Priority' },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setFilterMode(tab.id)}
                className={`px-3 py-1 rounded-full text-xs font-medium transition ${
                  filterMode === tab.id
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
          {emails.map((email) => {
            const isActive = selected?.id === email.id;
            return (
              <button
                key={email.id}
                onClick={() => handleSelectEmail(email)}
                className={`w-full text-left p-4 transition hover:bg-slate-50 ${
                  isActive ? 'bg-indigo-50/70 border-l-4 border-l-indigo-600' : ''
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <div className="flex items-center gap-2 min-w-0">
                    {!email.is_read && (
                      <span className="w-2 h-2 rounded-full bg-indigo-600 shrink-0" />
                    )}
                    <span
                      className={`text-sm truncate ${
                        email.is_read
                          ? 'font-medium text-slate-700'
                          : 'font-bold text-slate-900'
                      }`}
                    >
                      {email.sender_name || email.sender_email}
                    </span>
                  </div>
                  <span className="text-[11px] text-slate-400 shrink-0">
                    {new Date(email.received_at).toLocaleDateString()}
                  </span>
                </div>
                <p
                  className={`text-sm truncate mb-1 ${
                    email.is_read
                      ? 'text-slate-600'
                      : 'font-semibold text-slate-900'
                  }`}
                >
                  {email.subject}
                </p>
                <p className="text-xs text-slate-500 line-clamp-2 mb-2">
                  {email.snippet}
                </p>
                {email.analysis && (
                  <div className="flex flex-wrap gap-1">
                    <PriorityBadge priority={email.analysis.priority} />
                    <CategoryBadge category={email.analysis.category} />
                  </div>
                )}
              </button>
            );
          })}
          {!loading && emails.length === 0 && (
            <div className="p-8 text-center text-sm text-slate-400">
              No emails match your filters.
            </div>
          )}
        </div>
      </div>

      {/* Right Pane: Email Detail & AI Actions */}
      <div className="flex-1 overflow-y-auto p-6 space-y-5">
        {selected ? (
          <>
            {/* Email Header */}
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-xs space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <h3 className="text-xl font-bold text-slate-900 mb-2">
                    {selected.subject}
                  </h3>
                  <div className="flex items-center gap-2.5 text-sm text-slate-600">
                    <div className="w-8 h-8 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center font-semibold">
                      <User className="w-4 h-4" />
                    </div>
                    <div>
                      <span className="font-semibold text-slate-900">
                        {selected.sender_name}
                      </span>{' '}
                      <span className="text-slate-400">
                        &lt;{selected.sender_email}&gt;
                      </span>
                      <div className="text-xs text-slate-400">
                        {new Date(selected.received_at).toLocaleString()}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Agent Action Bar */}
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggleRead(selected)}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    {selected.is_read ? <Mail className="w-3.5 h-3.5" /> : <MailOpen className="w-3.5 h-3.5" />}
                    {selected.is_read ? 'Mark Unread' : 'Mark Read'}
                  </button>
                  <select
                    value={tone}
                    onChange={(e) => setTone(e.target.value)}
                    className="px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white text-slate-700"
                  >
                    {TONES.map((t) => (
                      <option key={t} value={t}>
                        {t} Tone
                      </option>
                    ))}
                  </select>
                  <button
                    onClick={handleRunAgentOnEmail}
                    disabled={agentBusy}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-sm font-medium transition shadow-xs"
                  >
                    <Sparkles className="w-4 h-4" />
                    {agentBusy ? 'Agent Running...' : 'Analyze & Draft Reply'}
                  </button>
                </div>
              </div>

              {feedback && (
                <div
                  className={`p-3 rounded-lg border text-sm ${
                    feedback.toLowerCase().includes('quota') ||
                    feedback.includes('429')
                      ? 'bg-amber-50 border-amber-200 text-amber-900'
                      : feedback.toLowerCase().includes('error') ||
                        feedback.toLowerCase().includes('failed')
                      ? 'bg-rose-50 border-rose-200 text-rose-800'
                      : 'bg-indigo-50 border-indigo-200 text-indigo-800'
                  }`}
                >
                  {feedback}
                </div>
              )}

              {/* Email Body */}
              <div className="pt-4 border-t border-slate-100 whitespace-pre-wrap text-sm text-slate-800 leading-relaxed">
                {selected.body}
              </div>

              {/* Thread History */}
              {selected.thread_history?.length > 0 && (
                <div className="pt-4 border-t border-slate-100 space-y-2">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Thread History
                  </h4>
                  {selected.thread_history.map((msg, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1"
                    >
                      <div className="flex justify-between text-slate-500 font-medium">
                        <span>{msg.sender}</span>
                        <span>{msg.timestamp}</span>
                      </div>
                      <p className="text-slate-700">{msg.body}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* AI Analysis Card */}
            {selected.analysis && (
              <div className="bg-white rounded-xl border border-indigo-200 p-5 shadow-xs space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Bot className="w-4 h-4 text-indigo-600" />
                    <h4 className="text-sm font-semibold text-slate-900">
                      AI Email Analysis
                    </h4>
                  </div>
                  <div className="flex items-center gap-2">
                    <PriorityBadge priority={selected.analysis.priority} />
                    <CategoryBadge category={selected.analysis.category} />
                  </div>
                </div>
                <p className="text-sm text-slate-700">{selected.analysis.summary}</p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2 text-xs">
                  <div className="p-2.5 rounded-lg bg-slate-50">
                    <span className="text-slate-400 block">Sentiment</span>
                    <span className="font-medium text-slate-800">
                      {selected.analysis.sentiment}
                    </span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50">
                    <span className="text-slate-400 block">Sender Intent</span>
                    <span className="font-medium text-slate-800">
                      {selected.analysis.sender_intent}
                    </span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50">
                    <span className="text-slate-400 block">Response Required</span>
                    <span className="font-medium text-slate-800">
                      {selected.analysis.response_required ? 'Yes' : 'No'}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* Associated Drafts */}
            {selected.drafts?.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-sm font-semibold text-slate-900">
                  Generated Drafts ({selected.drafts.length})
                </h4>
                {selected.drafts.map((draft) => (
                  <div
                    key={draft.id}
                    className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-3"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <DraftStatusBadge status={draft.status} />
                        <span className="text-xs text-slate-500">
                          Tone: {draft.tone} • v{draft.version}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        {draft.status === 'pending_approval' && (
                          <button
                            onClick={() => handleApproveDraft(draft.id)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            Approve
                          </button>
                        )}
                        {draft.status === 'approved' && (
                          <button
                            onClick={() => handleSendDraft(draft)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium"
                          >
                            <Send className="w-3.5 h-3.5" />
                            Send Approved Email
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="text-xs text-slate-500">
                      To: <span className="text-slate-800">{draft.recipient_email}</span> | Subject:{' '}
                      <span className="text-slate-800">{draft.subject}</span>
                    </div>
                    <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 whitespace-pre-wrap text-sm text-slate-800">
                      {draft.body}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        ) : (
          <div className="h-full flex flex-col items-center justify-center text-slate-400">
            <MailOpen className="w-10 h-10 mb-2 opacity-40" />
            <p className="text-sm">Select an email from the inbox to inspect it</p>
          </div>
        )}
      </div>
    </div>
  );
}
