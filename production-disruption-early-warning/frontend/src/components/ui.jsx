import React from 'react';

export function RiskBadge({ level }) {
  const norm = (level || 'LOW').toUpperCase();
  const styles = {
    CRITICAL: 'bg-rose-500/15 text-rose-300 border-rose-500/40 shadow-[0_0_10px_rgba(244,63,94,0.15)]',
    HIGH: 'bg-orange-500/15 text-orange-300 border-orange-500/40',
    MEDIUM: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    LOW: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold tracking-wide border transition-colors ${
        styles[norm] || styles.LOW
      }`}
    >
      {norm}
    </span>
  );
}

export function KpiCard({ title, value, subtitle, icon: Icon, accent = 'cyan', badge }) {
  const accents = {
    cyan: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/25',
    rose: 'text-rose-400 bg-rose-500/10 border-rose-500/25',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/25',
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/25',
    indigo: 'text-indigo-400 bg-indigo-500/10 border-indigo-500/25',
  };
  const topBars = {
    cyan: 'from-cyan-500/60 to-sky-500/10',
    rose: 'from-rose-500/60 to-orange-500/10',
    amber: 'from-amber-500/60 to-yellow-500/10',
    emerald: 'from-emerald-500/60 to-teal-500/10',
    indigo: 'from-indigo-500/60 to-violet-500/10',
  };
  return (
    <div className="relative overflow-hidden bg-slate-900/75 backdrop-blur-md border border-slate-800/90 hover:border-slate-700 rounded-xl p-4 shadow-lg shadow-black/20 flex flex-col justify-between transition-all duration-200 hover:-translate-y-0.5">
      <div className={`absolute top-0 inset-x-0 h-[2px] bg-gradient-to-r ${topBars[accent] || topBars.cyan}`} />
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{title}</p>
          <p className="text-2xl font-bold text-slate-50 mt-1.5 tabular-nums tracking-tight">{value}</p>
        </div>
        {Icon && (
          <div className={`p-2.5 rounded-xl border ${accents[accent] || accents.cyan}`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center justify-between gap-2">
        <span className="text-xs text-slate-400 truncate">{subtitle}</span>
        {badge}
      </div>
    </div>
  );
}

export function SectionCard({ title, subtitle, action, children, className = '' }) {
  return (
    <div
      className={`bg-slate-900/75 backdrop-blur-md border border-slate-800/90 hover:border-slate-700/80 rounded-xl p-5 shadow-lg shadow-black/20 transition-colors duration-200 ${className}`}
    >
      {(title || action) && (
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h3 className="text-sm sm:text-base font-semibold text-slate-100 tracking-tight">{title}</h3>
            {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </div>
  );
}

export function RiskGauge({ score = 0, level = 'LOW', label = 'Plant Risk Index' }) {
  const clamped = Math.max(0, Math.min(100, Number(score || 0)));
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;
  const strokeColor =
    clamped >= 80 ? '#f43f5e' : clamped >= 60 ? '#f97316' : clamped >= 30 ? '#f59e0b' : '#10b981';

  return (
    <div className="flex flex-col items-center justify-center">
      <div className="relative w-36 h-36 flex items-center justify-center">
        <svg className="w-36 h-36 -rotate-90" viewBox="0 0 128 128">
          <circle cx="64" cy="64" r={radius} stroke="#1e293b" strokeWidth="10" fill="none" />
          <circle
            cx="64"
            cy="64"
            r={radius}
            stroke={strokeColor}
            strokeWidth="10"
            strokeLinecap="round"
            fill="none"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            style={{ transition: 'stroke-dashoffset 0.6s cubic-bezier(0.16, 1, 0.3, 1)' }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold text-slate-50 tabular-nums">{clamped.toFixed(1)}</span>
          <span className="text-[10px] text-slate-400 uppercase tracking-wider">/ 100</span>
        </div>
      </div>
      <div className="mt-2 flex items-center gap-2">
        <span className="text-xs text-slate-400">{label}</span>
        <RiskBadge level={level} />
      </div>
    </div>
  );
}

export function HealthBar({ value = 100 }) {
  const pct = Math.max(0, Math.min(100, Number(value || 0)));
  const color = pct < 50 ? 'bg-rose-500' : pct < 75 ? 'bg-amber-400' : 'bg-emerald-400';
  return (
    <div className="flex items-center gap-2 min-w-[90px]">
      <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
        <div className={`h-full ${color} rounded-full transition-all duration-300`} style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono text-[11px] text-slate-200 tabular-nums w-10 text-right">{pct.toFixed(0)}%</span>
    </div>
  );
}

export function ChartTooltip({ active, payload, label, unitSuffix = '' }) {
  if (!active || !payload || !payload.length) return null;
  return (
    <div className="bg-slate-950/95 backdrop-blur-md border border-slate-700/80 rounded-xl px-3 py-2.5 shadow-xl text-xs">
      {label && <div className="font-semibold text-slate-200 mb-1.5 border-b border-slate-800 pb-1">{label}</div>}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-slate-300">
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{ backgroundColor: entry.color || entry.fill || '#22d3ee' }}
              />
              {entry.name}
            </span>
            <span className="font-mono font-semibold text-slate-100 tabular-nums">
              {typeof entry.value === 'number' ? entry.value.toLocaleString() : entry.value}
              {unitSuffix}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function LoadingState({ label = 'Loading live analytics...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-slate-400 text-sm gap-3">
      <div className="w-7 h-7 border-2 border-cyan-400 border-t-transparent rounded-full animate-spin" />
      <span className="text-xs tracking-wide">{label}</span>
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
