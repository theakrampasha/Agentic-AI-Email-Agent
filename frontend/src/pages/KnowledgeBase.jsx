import React, { useEffect, useState } from 'react';
import { BookOpen, Plus, Trash2 } from 'lucide-react';
import { monitoringApi } from '../api/client';
import { useUI } from '../components/UIModals';

export default function KnowledgeBase({ selectedAccountId }) {
  const { confirm, toast } = useUI();
  const [data, setData] = useState({ custom_entries: [], default_kb: {} });
  const [form, setForm] = useState({
    entry_type: 'faq',
    title: '',
    category: 'General Enquiry',
    content: '',
  });

  const loadKB = async () => {
    const res = await monitoringApi.listKB(selectedAccountId || undefined);
    setData(res);
  };

  useEffect(() => {
    loadKB();
  }, [selectedAccountId]);

  const handleAdd = async (e) => {
    e.preventDefault();
    await monitoringApi.createKB({
      ...form,
      account_id: selectedAccountId || null,
      keywords: form.title.toLowerCase().split(/\s+/),
    });
    setForm({ ...form, title: '', content: '' });
    await loadKB();
  };

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Knowledge Base</h2>
        <p className="text-sm text-slate-500">
          Verified company policies, FAQs, and templates used to ground AI replies
        </p>
      </div>

      <form
        onSubmit={handleAdd}
        className="bg-white text-slate-900 rounded-xl border border-slate-200 p-5 space-y-3"
      >
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Plus className="w-4 h-4 text-indigo-600" /> Add Knowledge Base Entry
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <select
            value={form.entry_type}
            onChange={(e) => setForm({ ...form, entry_type: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg bg-white"
          >
            <option value="faq">FAQ</option>
            <option value="policy">Policy</option>
            <option value="template">Template</option>
            <option value="company">Company Info</option>
          </select>
          <input
            type="text"
            required
            placeholder="Title / Question"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            className="px-3 py-2 border border-slate-200 rounded-lg sm:col-span-2"
          />
        </div>
        <textarea
          rows={3}
          required
          placeholder="Verified answer or policy details..."
          value={form.content}
          onChange={(e) => setForm({ ...form, content: e.target.value })}
          className="w-full p-3 text-xs border border-slate-200 rounded-lg"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
        >
          Save Entry
        </button>
      </form>

      {data.custom_entries?.length > 0 && (
        <div className="space-y-2.5">
          <h3 className="text-sm font-semibold">Custom Account Entries</h3>
          {data.custom_entries.map((item) => (
            <div
              key={item.id}
              className="bg-white text-slate-900 rounded-xl border border-slate-200 p-4 flex justify-between gap-4"
            >
              <div>
                <span className="text-[11px] uppercase font-mono text-indigo-600">
                  {item.entry_type}
                </span>
                <h4 className="font-semibold text-sm">{item.title}</h4>
                <p className="text-xs text-slate-600 mt-1">{item.content}</p>
              </div>
              <button
                onClick={() =>
                  confirm({
                    variant: 'danger',
                    title: 'Delete Knowledge Base Entry',
                    message: `Delete "${item.title}" from your knowledge base?`,
                    confirmLabel: 'Delete Entry',
                    onConfirm: async () => {
                      await monitoringApi.deleteKB(item.id);
                      toast({ type: 'success', title: 'Entry Deleted', message: `"${item.title}" removed.` });
                      await loadKB();
                    },
                  })
                }
                className="p-2 text-rose-600 hover:bg-rose-50 rounded-lg h-fit"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="space-y-2.5">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-indigo-600" /> Default Company Policies & FAQs
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {(data.default_kb?.policies || []).map((p) => (
            <div key={p.id} className="bg-white text-slate-900 rounded-xl border border-slate-200 p-4">
              <span className="text-[11px] font-mono text-indigo-600">{p.id}</span>
              <h4 className="font-semibold text-sm">{p.title}</h4>
              <p className="text-xs text-slate-600 mt-1">{p.content}</p>
            </div>
          ))}
          {(data.default_kb?.faqs || []).map((f) => (
            <div key={f.id} className="bg-white text-slate-900 rounded-xl border border-slate-200 p-4">
              <span className="text-[11px] font-mono text-emerald-600">{f.id}</span>
              <h4 className="font-semibold text-sm">{f.question}</h4>
              <p className="text-xs text-slate-600 mt-1">{f.answer}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
