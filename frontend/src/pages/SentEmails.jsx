import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Eye, Send, X } from 'lucide-react';
import { monitoringApi } from '../api/client';
import { CategoryBadge } from '../components/Badges';
import { FilterToolbar, PageHeader, PaginationBar } from '../components/DetailPageControls';

export default function SentEmails({ selectedAccountId }) {
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [sentMode, setSentMode] = useState(searchParams.get('mode') || '');
  const [category, setCategory] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [categories, setCategories] = useState([]);
  const [selected, setSelected] = useState(null);
  const pageSize = 15;

  useEffect(() => {
    const modeParam = searchParams.get('mode');
    if (modeParam !== null) setSentMode(modeParam);
  }, [searchParams]);

  useEffect(() => {
    monitoringApi.getTones().then((d) => setCategories(d.categories || [])).catch(() => {});
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await monitoringApi.sentDetailed({
        account_id: selectedAccountId || undefined,
        sent_mode: sentMode || undefined,
        category: category || undefined,
        search: search.trim() || undefined,
        page,
        page_size: pageSize,
      });
      setItems(res.items || []);
      setTotal(res.total || 0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedAccountId, sentMode, category, search, page]);

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <PageHeader
        title={sentMode === 'auto_rule' ? 'Auto-Replied Emails' : 'Sent Emails'}
        subtitle="Inspect automatically sent and manually approved outgoing replies"
        onRefresh={loadData}
        loading={loading}
      />

      <FilterToolbar
        search={search}
        onSearchChange={(v) => { setSearch(v); setPage(1); }}
        onClear={() => {
          setSearch('');
          setSentMode('');
          setCategory('');
          setPage(1);
        }}
      >
        <select
          value={sentMode}
          onChange={(e) => { setSentMode(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Sent Modes</option>
          <option value="auto_rule">Automatic Replies</option>
          <option value="human_approved">Manually Approved</option>
        </select>
        <select
          value={category}
          onChange={(e) => { setCategory(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Categories</option>
          {categories.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </FilterToolbar>

      <div className="space-y-3">
        {items.map((item) => (
          <div
            key={item.id}
            className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-2.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Send className="w-4 h-4 text-emerald-600" />
                <span className="font-semibold text-sm">{item.original_subject}</span>
                <CategoryBadge category={item.category} />
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                    item.sent_mode === 'auto_rule'
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-blue-100 text-blue-700'
                  }`}
                >
                  {item.sent_mode === 'auto_rule' ? 'Automatic Reply' : 'Human Approved'}
                </span>
                <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
                  {item.sending_status}
                </span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <button
                  onClick={() => setSelected(item)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-50 font-medium"
                >
                  <Eye className="w-3.5 h-3.5" /> View Original & Reply
                </button>
                <span className="text-slate-400">
                  {new Date(item.sent_at).toLocaleString()}
                </span>
              </div>
            </div>
            <p className="text-xs text-slate-500">
              Recipient: <strong>{item.recipient_name}</strong> &lt;{item.recipient_email}&gt; • Tone: {item.tone}
              {item.matched_rule ? ` • Rule/Policy: ${item.matched_rule}` : ''}
            </p>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-100 text-xs whitespace-pre-wrap text-slate-700">
              {item.body}
            </div>
          </div>
        ))}
        {!loading && items.length === 0 && (
          <div className="bg-white text-slate-400 rounded-xl border border-slate-200 p-10 text-center text-sm">
            No sent emails match the selected filters.
          </div>
        )}
      </div>

      <PaginationBar page={page} pageSize={pageSize} total={total} onPageChange={setPage} />

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="bg-white text-slate-900 rounded-2xl border border-slate-200 max-w-2xl w-full p-6 space-y-4 max-h-[85vh] overflow-y-auto shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <h3 className="font-bold text-sm">{selected.original_subject}</h3>
              <button onClick={() => setSelected(null)} className="p-1 rounded hover:bg-slate-100">
                <X className="w-4 h-4" />
              </button>
            </div>
            {selected.original_body && (
              <div className="space-y-1">
                <h4 className="text-xs font-semibold text-slate-500">Original Incoming Email</h4>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs whitespace-pre-wrap">
                  {selected.original_body}
                </div>
              </div>
            )}
            <div className="space-y-1">
              <h4 className="text-xs font-semibold text-emerald-700">Sent AI Reply ({selected.tone})</h4>
              <div className="p-3 rounded-lg bg-emerald-50/50 border border-emerald-200 text-xs whitespace-pre-wrap">
                {selected.body}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
