import React from 'react';

export function PriorityBadge({ priority }) {
  const styles = {
    High: 'bg-rose-100 text-rose-700 border-rose-200',
    Medium: 'bg-amber-100 text-amber-700 border-amber-200',
    Low: 'bg-emerald-100 text-emerald-700 border-emerald-200',
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border ${
        styles[priority] || 'bg-slate-100 text-slate-700 border-slate-200'
      }`}
    >
      {priority || 'Unranked'}
    </span>
  );
}

export function CategoryBadge({ category }) {
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-indigo-50 text-indigo-700 border border-indigo-200">
      {category}
    </span>
  );
}

export function DraftStatusBadge({ status }) {
  const map = {
    pending_approval: {
      label: 'Pending Approval',
      cls: 'bg-amber-100 text-amber-800 border-amber-200',
    },
    approved: {
      label: 'Approved',
      cls: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    },
    sent: {
      label: 'Sent',
      cls: 'bg-blue-100 text-blue-800 border-blue-200',
    },
    rejected: {
      label: 'Rejected',
      cls: 'bg-slate-200 text-slate-700 border-slate-300',
    },
  };
  const info = map[status] || {
    label: status,
    cls: 'bg-slate-100 text-slate-700 border-slate-200',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${info.cls}`}
    >
      {info.label}
    </span>
  );
}
