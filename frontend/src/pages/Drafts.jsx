import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Edit3,
  Eye,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  X,
  XCircle,
} from 'lucide-react';
import { draftsApi, monitoringApi } from '../api/client';
import { CategoryBadge, DraftStatusBadge, PriorityBadge } from '../components/Badges';
import { FilterToolbar, PageHeader, PaginationBar } from '../components/DetailPageControls';
import { useUI } from '../components/UIModals';

const TONES = ['Formal', 'Professional', 'Casual', 'Friendly', 'Welcoming', 'Polite', 'Empathetic', 'Business', 'Concise', 'Enthusiastic', 'Apologetic', 'Custom'];

export default function Drafts({ initialFilter = '', accounts = [], selectedAccountId = null, onMutate }) {
  const { confirm, toast: notify } = useUI();
  const [drafts, setDrafts] = useState([]);
  const [total, setTotal] = useState(0);
  const [statusFilter, setStatusFilter] = useState(initialFilter);
  const [category, setCategory] = useState('');
  const [priority, setPriority] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [categories, setCategories] = useState([]);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState({
    recipient_email: '',
    subject: '',
    body: '',
    tone: 'Professional',
  });
  const [regenTone, setRegenTone] = useState('Professional');
  const [busyId, setBusyId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState('');
  const [modalData, setModalData] = useState(null);
  const pageSize = 15;

  const loadDrafts = async () => {
    setLoading(true);
    try {
      const res = await draftsApi.detailed({
        status: statusFilter || undefined,
        account_id: selectedAccountId || undefined,
        category: category || undefined,
        priority: priority || undefined,
        search: search.trim() || undefined,
        page,
        page_size: pageSize,
      });
      setDrafts(res.items || []);
      setTotal(res.total || 0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    monitoringApi.getTones().then((d) => setCategories(d.categories || [])).catch(() => {});
  }, []);

  useEffect(() => {
    setStatusFilter(initialFilter);
    setPage(1);
  }, [initialFilter]);

  useEffect(() => {
    loadDrafts();
  }, [statusFilter, selectedAccountId, category, priority, search, page]);

  const startEditing = (draft) => {
    setEditingId(draft.id);
    setEditForm({
      recipient_email: draft.recipient_email,
      subject: draft.subject,
      body: draft.body,
      tone: draft.tone,
    });
  };

  const handleSaveEdit = async (draftId) => {
    setBusyId(draftId);
    setToast('');
    try {
      const updated = await draftsApi.update(draftId, editForm);
      setEditingId(null);
      setToast(
        updated.status === 'pending_approval'
          ? 'Draft saved. Previous approval was invalidated — please re-approve before sending.'
          : 'Draft updated.'
      );
      await loadDrafts();
      onMutate?.();
    } catch (err) {
      setToast(err.response?.data?.detail || 'Failed to save draft.');
    } finally {
      setBusyId(null);
    }
  };

  const handleRegenerate = async (draftId) => {
    setBusyId(draftId);
    setToast('');
    try {
      await draftsApi.regenerate(draftId, { tone: regenTone });
      setToast(`Draft regenerated in ${regenTone} tone (pending approval).`);
      await loadDrafts();
      onMutate?.();
    } catch (err) {
      setToast(err.response?.data?.detail || 'Failed to regenerate draft.');
    } finally {
      setBusyId(null);
    }
  };

  const getSenderAccountLabel = (draft) => {
    const acc = accounts.find((a) => a.id === draft.account_id);
    return acc ? `${acc.display_name} (${acc.email_address})` : 'Connected Account';
  };

  const handleApprove = async (draftId) => {
    confirm({
      variant: 'success',
      title: 'Approve Email Response',
      message: 'Approve this AI-generated response and lock its content integrity hash?',
      confirmLabel: 'Approve',
      onConfirm: async () => {
        await draftsApi.approve(draftId);
        notify({ type: 'success', title: 'Draft Approved', message: 'Response approved and ready to send.' });
        await loadDrafts();
        onMutate?.();
      },
    });
  };

  const handleApproveAndSend = async (draft) => {
    confirm({
      variant: 'confirm',
      title: 'Confirm Email Sending',
      message: 'Are you sure you want to send this approved AI-generated email response?',
      emailPreview: {
        senderAccount: getSenderAccountLabel(draft),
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
        const approved = draft.status === 'approved' ? draft : await draftsApi.approve(draft.id);
        await draftsApi.send(approved.id, {
          recipient_email: approved.recipient_email,
          subject: approved.subject,
          body: approved.body,
        });
        notify({
          type: 'success',
          title: 'Email Sent Successfully',
          message: 'Your approved email response has been sent successfully.',
          duration: 5000,
        });
        await loadDrafts();
        onMutate?.();
      },
    });
  };

  const handleReject = async (draftId) => {
    confirm({
      variant: 'danger',
      title: 'Reject Email Response',
      message: 'Are you sure you want to reject this draft? It will not be sent.',
      confirmLabel: 'Reject',
      onConfirm: async () => {
        await draftsApi.reject(draftId);
        notify({ type: 'info', title: 'Draft Rejected', message: 'The response was marked as rejected.' });
        await loadDrafts();
        onMutate?.();
      },
    });
  };

  const handleProtectedSend = async (draft) => {
    await handleApproveAndSend(draft);
  };

  const isApprovalQueue = initialFilter === 'pending_approval';

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <PageHeader
        title={isApprovalQueue ? 'Pending Approvals' : 'AI Replies & Drafts'}
        subtitle={
          isApprovalQueue
            ? 'Review, edit, approve, reject, or send emails waiting for human authorization'
            : 'All AI-generated email responses across pending, approved, sent, and rejected states'
        }
        onRefresh={loadDrafts}
        loading={loading}
      />

      <FilterToolbar
        search={search}
        onSearchChange={(v) => { setSearch(v); setPage(1); }}
        onClear={() => {
          setSearch('');
          setStatusFilter(initialFilter);
          setCategory('');
          setPriority('');
          setPage(1);
        }}
      >
        <select
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Statuses</option>
          <option value="pending_approval">Pending Approval</option>
          <option value="approved">Approved</option>
          <option value="sent">Sent</option>
          <option value="rejected">Rejected</option>
        </select>
        <select
          value={category}
          onChange={(e) => { setCategory(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Categories</option>
          {categories.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select
          value={priority}
          onChange={(e) => { setPriority(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Priorities</option>
          <option value="High">High</option>
          <option value="Medium">Medium</option>
          <option value="Low">Low</option>
        </select>
      </FilterToolbar>

      {toast && (
        <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-800 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      <div className="space-y-4">
        {drafts.map((draft) => {
          const isEditing = editingId === draft.id;
          const isBusy = busyId === draft.id;

          return (
            <div
              key={draft.id}
              className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 shadow-xs space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <DraftStatusBadge status={draft.status} />
                  <CategoryBadge category={draft.category} />
                  <PriorityBadge priority={draft.priority} />
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-100 text-slate-700">
                    {draft.risk_level} Risk
                  </span>
                  <span className="text-xs text-slate-500">
                    v{draft.version} • {draft.tone} • {new Date(draft.created_at).toLocaleString()}
                  </span>
                  {draft.approval_hash && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[11px] font-mono border border-emerald-200">
                      <ShieldCheck className="w-3 h-3" /> Hash Locked
                    </span>
                  )}
                </div>

                {draft.status !== 'sent' && !isEditing && (
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => setModalData({ title: `Original Email: ${draft.original_subject}`, body: draft.original_body })}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                    >
                      <Eye className="w-3.5 h-3.5" /> View Email
                    </button>
                    <button
                      onClick={() => startEditing(draft)}
                      disabled={isBusy}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                    >
                      <Edit3 className="w-3.5 h-3.5" /> Edit
                    </button>
                    <div className="inline-flex items-center border border-slate-200 rounded-lg overflow-hidden">
                      <select
                        value={regenTone}
                        onChange={(e) => setRegenTone(e.target.value)}
                        className="px-2 py-1.5 text-xs bg-slate-50 border-r border-slate-200"
                      >
                        {TONES.map((t) => <option key={t} value={t}>{t}</option>)}
                      </select>
                      <button
                        onClick={() => handleRegenerate(draft.id)}
                        disabled={isBusy}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-50"
                      >
                        <RefreshCw className={`w-3.5 h-3.5 ${isBusy ? 'animate-spin' : ''}`} /> Regenerate
                      </button>
                    </div>
                    {draft.status !== 'approved' && (
                      <button
                        onClick={() => handleApprove(draft.id)}
                        disabled={isBusy}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                      </button>
                    )}
                    {draft.status === 'pending_approval' && (
                      <button
                        onClick={() => handleApproveAndSend(draft)}
                        disabled={isBusy}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium"
                      >
                        <Send className="w-3.5 h-3.5" /> Approve & Send
                      </button>
                    )}
                    {draft.status === 'approved' && (
                      <button
                        onClick={() => handleProtectedSend(draft)}
                        disabled={isBusy}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium"
                      >
                        <Send className="w-3.5 h-3.5" /> Send Approved
                      </button>
                    )}
                    {draft.status !== 'rejected' && (
                      <button
                        onClick={() => handleReject(draft.id)}
                        disabled={isBusy}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 text-xs font-medium"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </button>
                    )}
                  </div>
                )}
              </div>

              {draft.approval_reason && (
                <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
                  <strong>Approval Reason:</strong> {draft.approval_reason}
                </div>
              )}

              {isEditing ? (
                <div className="space-y-3 bg-slate-50 p-4 rounded-xl border border-slate-200">
                  {draft.status === 'approved' && (
                    <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-2.5">
                      Warning: Saving any change will invalidate approval and require re-approval.
                    </div>
                  )}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <input
                      type="email"
                      value={editForm.recipient_email}
                      onChange={(e) => setEditForm({ ...editForm, recipient_email: e.target.value })}
                      className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
                    />
                    <input
                      type="text"
                      value={editForm.subject}
                      onChange={(e) => setEditForm({ ...editForm, subject: e.target.value })}
                      className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
                    />
                  </div>
                  <textarea
                    rows={5}
                    value={editForm.body}
                    onChange={(e) => setEditForm({ ...editForm, body: e.target.value })}
                    className="w-full px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
                  />
                  <div className="flex justify-end gap-2">
                    <button onClick={() => setEditingId(null)} className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs">
                      Cancel
                    </button>
                    <button onClick={() => handleSaveEdit(draft.id)} disabled={isBusy} className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium">
                      <Save className="w-3.5 h-3.5" /> Save Changes
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="text-xs text-slate-500">
                    <strong>From:</strong> {draft.sender_name || draft.sender_email} &nbsp;|&nbsp;{' '}
                    <strong>To:</strong> {draft.recipient_email} &nbsp;|&nbsp;{' '}
                    <strong>Subject:</strong> {draft.subject}
                  </div>
                  <div className="p-4 rounded-lg bg-slate-50 border border-slate-200 whitespace-pre-wrap text-sm text-slate-800">
                    {draft.body}
                  </div>
                </div>
              )}
            </div>
          );
        })}

        {!loading && drafts.length === 0 && (
          <div className="bg-white text-slate-400 rounded-xl border border-slate-200 p-10 text-center text-sm">
            No responses match the selected filters.
          </div>
        )}
      </div>

      <PaginationBar page={page} pageSize={pageSize} total={total} onPageChange={setPage} />

      {modalData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="bg-white text-slate-900 rounded-2xl border border-slate-200 max-w-xl w-full p-5 space-y-3 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <h3 className="font-bold text-sm">{modalData.title}</h3>
              <button onClick={() => setModalData(null)} className="p-1 rounded hover:bg-slate-100">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs whitespace-pre-wrap max-h-80 overflow-y-auto">
              {modalData.body}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
