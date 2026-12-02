import React, { useEffect, useState } from 'react';
import { Eye, Sparkles, X } from 'lucide-react';
import { emailsApi, monitoringApi } from '../api/client';
import { CategoryBadge, PriorityBadge } from '../components/Badges';
import { FilterToolbar, PageHeader, PaginationBar } from '../components/DetailPageControls';

export default function EmailsAnalyzed({ selectedAccountId }) {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [priority, setPriority] = useState('');
  const [riskLevel, setRiskLevel] = useState('');
  const [sortDir, setSortDir] = useState('desc');
  const [page, setPage] = useState(1);
  const [categories, setCategories] = useState([]);
  const [selected, setSelected] = useState(null);
  const pageSize = 15;

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await emailsApi.analyzed({
        account_id: selectedAccountId || undefined,
        search: search.trim() || undefined,
        category: category || undefined,
        priority: priority || undefined,
        risk_level: riskLevel || undefined,
        sort_dir: sortDir,
        page,
        page_size: pageSize,
      });
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load analyzed emails.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    monitoringApi.getTones().then((d) => setCategories(d.categories || [])).catch(() => {});
  }, []);

  useEffect(() => {
    loadData();
  }, [selectedAccountId, search, category, priority, riskLevel, sortDir, page]);

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <PageHeader
        title="Emails Analyzed"
        subtitle="Complete AI classification, sentiment, priority, risk level, and intent breakdown"
        onRefresh={loadData}
        loading={loading}
      />

      <FilterToolbar
        search={search}
        onSearchChange={(v) => { setSearch(v); setPage(1); }}
        onClear={() => {
          setSearch('');
          setCategory('');
          setPriority('');
          setRiskLevel('');
          setSortDir('desc');
          setPage(1);
        }}
      >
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
        <select
          value={riskLevel}
          onChange={(e) => { setRiskLevel(e.target.value); setPage(1); }}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Risk Levels</option>
          <option value="Low">Low Risk</option>
          <option value="Medium">Medium Risk</option>
          <option value="High">High Risk</option>
        </select>
        <select
          value={sortDir}
          onChange={(e) => setSortDir(e.target.value)}
          className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
        >
          <option value="desc">Newest First</option>
          <option value="asc">Oldest First</option>
        </select>
      </FilterToolbar>

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">
          {error}
        </div>
      )}

      <div className="bg-white text-slate-900 rounded-xl border border-slate-200 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase">
            <tr>
              <th className="px-4 py-3">Subject & Sender</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">Priority & Risk</th>
              <th className="px-4 py-3">Sentiment & Intent</th>
              <th className="px-4 py-3">Analyzed At</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((row) => (
              <tr key={row.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 max-w-xs">
                  <p className="font-semibold text-slate-900 truncate">{row.subject}</p>
                  <p className="text-slate-500 truncate">{row.sender_name || row.sender_email} &lt;{row.sender_email}&gt;</p>
                  <p className="text-slate-600 line-clamp-1 mt-0.5">{row.summary}</p>
                </td>
                <td className="px-4 py-3">
                  <CategoryBadge category={row.category} />
                  <div className="text-[11px] text-slate-400 mt-1">{row.recommended_action}</div>
                </td>
                <td className="px-4 py-3 space-y-1">
                  <div><PriorityBadge priority={row.priority} /></div>
                  <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-medium ${
                    row.risk_level === 'High' ? 'bg-rose-100 text-rose-700' :
                    row.risk_level === 'Medium' ? 'bg-amber-100 text-amber-700' :
                    'bg-emerald-100 text-emerald-700'
                  }`}>
                    {row.risk_level} Risk
                  </span>
                </td>
                <td className="px-4 py-3 max-w-xs">
                  <span className="font-medium text-slate-800">{row.sentiment}</span>
                  <p className="text-slate-500 line-clamp-2">{row.sender_intent}</p>
                </td>
                <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                  {new Date(row.analyzed_at).toLocaleString()}
                </td>
                <td className="px-4 py-3 text-right">
                  <button
                    onClick={() => setSelected(row)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-blue-50 text-blue-700 border border-blue-200 font-medium hover:bg-blue-100"
                  >
                    <Eye className="w-3.5 h-3.5" /> View Analysis
                  </button>
                </td>
              </tr>
            ))}
            {!loading && items.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                  No analyzed emails match the current filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <PaginationBar page={page} pageSize={pageSize} total={total} onPageChange={setPage} />

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="bg-white text-slate-900 rounded-2xl border border-slate-200 max-w-2xl w-full p-6 space-y-4 max-h-[85vh] overflow-y-auto shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-blue-600" />
                <h3 className="font-bold text-base">AI Analysis Details</h3>
              </div>
              <button onClick={() => setSelected(null)} className="p-1 rounded hover:bg-slate-100">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="text-xs space-y-2">
              <p><strong>Subject:</strong> {selected.subject}</p>
              <p><strong>Sender:</strong> {selected.sender_name} &lt;{selected.sender_email}&gt;</p>
              <div className="flex flex-wrap gap-2 pt-1">
                <CategoryBadge category={selected.category} />
                <PriorityBadge priority={selected.priority} />
                <span className="px-2 py-0.5 rounded-full bg-blue-100 text-blue-700 font-medium">
                  Tone: {selected.recommended_tone}
                </span>
                <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-medium">
                  Confidence: {Math.round((selected.confidence_score || 0.85) * 100)}%
                </span>
              </div>
              <div className="p-3 rounded-lg bg-blue-50 border border-blue-100">
                <strong>Summary:</strong> {selected.summary}
              </div>
              <p><strong>Detected Intent:</strong> {selected.sender_intent}</p>
              <p><strong>Recommended Action:</strong> {selected.recommended_action}</p>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 whitespace-pre-wrap max-h-48 overflow-y-auto">
                {selected.body}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
