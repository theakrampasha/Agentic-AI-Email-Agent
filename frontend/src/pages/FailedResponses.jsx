import React, { useEffect, useState } from 'react';
import { AlertOctagon, CheckCircle2, Eye, RefreshCw, X } from 'lucide-react';
import { failedApi } from '../api/client';
import { FilterToolbar, PageHeader, PaginationBar } from '../components/DetailPageControls';
import { useUI } from '../components/UIModals';

export default function FailedResponses({ selectedAccountId, onMutate }) {
  const { confirm, toast: notify } = useUI();
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('active');
  const [stage, setStage] = useState('');
  const [page, setPage] = useState(1);
  const [modalData, setModalData] = useState(null); // { title, body }
  const [busyId, setBusyId] = useState(null);
  const pageSize = 15;

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await failedApi.list({
        account_id: selectedAccountId || undefined,
        status: status || undefined,
        failure_stage: stage || undefined,
        search: search.trim() || undefined,
        page,
        page_size: pageSize,
      });
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load failure records.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedAccountId, status, stage, search, page]);

  const handleRetry = async (item) => {
    confirm({
      variant: 'confirm',
      title: 'Retry Failed Operation',
      message: `Retry the failed ${item.failure_stage} stage for "${item.email_subject}"?`,
      confirmLabel: 'Retry Now',
      loadingText: 'Retrying...',
      onConfirm: async () => {
        await failedApi.retry(item.id);
        notify({ type: 'success', title: 'Retry Succeeded', message: `Failure #${item.id} resolved.` });
        await loadData();
        onMutate?.();
      },
    });
  };

  const handleResolve = async (item) => {
    setBusyId(item.id);
    setToast('');
    try {
      await failedApi.resolve(item.id);
      setToast(`Failure #${item.id} marked as resolved.`);
      await loadData();
      onMutate?.();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <PageHeader
        title="Failed Responses"
        subtitle="Inspect failed AI processing or SMTP delivery operations, safely retry, or mark resolved"
        onRefresh={loadData}
        loading={loading}
      />

      <FilterToolbar
        search={search}
        onSearchChange={(v) => { setSearch(v); setPage(1); }}
        onClear={() => {
          setSearch('');
          setStatus('active');
          setStage('');
          setPage(1);
        }}
      >
        <select
          value={status}
          onChange={(e) => { setStatus(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="active">Active Failures</option>
          <option value="">All Statuses</option>
          <option value="failed">Failed</option>
          <option value="needs_reconciliation">Needs Reconciliation</option>
          <option value="resolved">Resolved</option>
        </select>
        <select
          value={stage}
          onChange={(e) => { setStage(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Stages</option>
          <option value="analysis">Analysis</option>
          <option value="generation">Generation</option>
          <option value="smtp_send">SMTP Send</option>
          <option value="agent_run">Agent Run</option>
        </select>
      </FilterToolbar>

      {toast && (
        <div className="p-3 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-800 text-xs">
          {toast}
        </div>
      )}
      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">
          {error}
        </div>
      )}

      <div className="space-y-3">
        {items.map((item) => (
          <div
            key={item.id}
            className="bg-white text-slate-900 rounded-xl border border-slate-200 p-4 space-y-3"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <AlertOctagon className="w-4 h-4 text-rose-600" />
                  <span className="font-semibold text-sm">{item.email_subject}</span>
                  <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                    item.status === 'resolved' ? 'bg-emerald-100 text-emerald-700' :
                    item.status === 'needs_reconciliation' ? 'bg-amber-100 text-amber-800' :
                    'bg-rose-100 text-rose-700'
                  }`}>
                    {item.status}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[11px] font-mono">
                    {item.failure_type} {item.error_code ? `(${item.error_code})` : ''}
                  </span>
                </div>
                <p className="text-xs text-slate-500">
                  Email #{item.email_id || '—'} • {item.sender_or_recipient || 'N/A'} • Category: {item.email_category} • Stage: <span className="font-mono">{item.failure_stage}</span> • Retries: {item.retry_attempts} • {new Date(item.created_at).toLocaleString()}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => setModalData({ title: 'Error Details', body: item.failure_reason })}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                >
                  <Eye className="w-3.5 h-3.5" /> View Error Details
                </button>
                {item.original_email_body && (
                  <button
                    onClick={() => setModalData({ title: 'Original Email', body: item.original_email_body })}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                  >
                    View Original Email
                  </button>
                )}
                {item.generated_response_body && (
                  <button
                    onClick={() => setModalData({ title: 'Generated Response', body: item.generated_response_body })}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium hover:bg-slate-50"
                  >
                    View Generated Response
                  </button>
                )}
                {item.status !== 'resolved' && (
                  <>
                    <button
                      disabled={busyId === item.id}
                      onClick={() => handleRetry(item)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${busyId === item.id ? 'animate-spin' : ''}`} />
                      Retry Failed Operation
                    </button>
                    <button
                      disabled={busyId === item.id}
                      onClick={() => handleResolve(item)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Mark as Resolved
                    </button>
                  </>
                )}
              </div>
            </div>
            <p className="text-xs text-rose-700 bg-rose-50 border border-rose-100 rounded-lg p-2.5">
              {item.failure_reason}
            </p>
          </div>
        ))}
        {!loading && items.length === 0 && (
          <div className="bg-white text-slate-400 rounded-xl border border-slate-200 p-10 text-center text-sm">
            No failed responses match your filters.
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
