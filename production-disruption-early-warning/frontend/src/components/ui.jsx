import React from 'react';

export function RiskBadge({ level }) {
  const norm = (level || 'LOW').toUpperCase();
  const styles = {
    CRITICAL: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    HIGH: 'bg-orange-500/15 text-orange-300 border-orange-500/40',
    MEDIUM: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    LOW: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
        styles[norm] || styles.LOW
      }`}
    >
      {norm}
    </span>
  );
}

export function KpiCard({ title, value, subtitle, icon: Icon, accent = 'cyan', badge }) {
  const accents = {
    cyan: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/20',
    rose: 'text-rose-400 bg-rose-500/10 border-rose-500/20',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
    indigo: 'text-indigo-400 bg-indigo-500/10 border-indigo-500/20',
  };
  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-xl p-4 shadow-sm flex flex-col justify-between">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <p className="text-2xl font-bold text-slate-100 mt-1.5">{value}</p>
        </div>
        {Icon && (
          <div className={`p-2.5 rounded-lg border ${accents[accent] || accents.cyan}`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center justify-between gap-2">
        <span className="text-xs text-slate-400">{subtitle}</span>
        {badge}
      </div>
    </div>
  );
}

export function SectionCard({ title, subtitle, action, children, className = '' }) {
  return (
    <div className={`bg-slate-900/90 border border-slate-800 rounded-xl p-5 shadow-sm ${className}`}>
      {(title || action) && (
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h3 className="text-base font-semibold text-slate-100">{title}</h3>
            {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </div>
  );
}

export function LoadingState({ label = 'Loading live analytics...' }) {
  return (
    <div className="flex items-center justify-center py-16 text-slate-400 text-sm">
      <div className="w-4 h-4 border-2 border-cyan-400 border-t-transparent rounded-full animate-spin mr-3" />
      {label}
    </div>
  );
}

export function formatCurrency(num) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(Number(num || 0));
}
