import React from 'react';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';

export default function KpiCard({
  title,
  value,
  unit = '',
  comparison,
  trend = 'neutral',
  trendTone = 'neutral',
  icon: Icon,
  onClick,
}) {
  const toneColor = {
    good: 'text-[#22A06B]',
    warn: 'text-[#D99A32]',
    bad: 'text-[#C65353]',
    neutral: 'text-[#A8B4C0]',
  }[trendTone] || 'text-[#A8B4C0]';

  const TrendIcon = trend === 'up' ? ArrowUpRight : trend === 'down' ? ArrowDownRight : Minus;

  return (
    <div
      onClick={onClick}
      className={`relative overflow-hidden gloss-card rounded-md p-3.5 flex flex-col justify-between ${
        onClick ? 'cursor-pointer hover:-translate-y-0.5' : ''
      }`}
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-white/30 to-transparent"
      />
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#A8B4C0]">
          {title}
        </span>
        {Icon && (
          <div className="p-1.5 rounded gloss-control text-[#5B91C9]">
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>

      <div className="mt-2 flex items-baseline gap-1.5">
        <span className="text-xl font-bold text-[#F1F5F9] font-mono tabular-nums">{value}</span>
        {unit && <span className="text-xs text-[#A8B4C0] font-medium">{unit}</span>}
      </div>

      {comparison && (
        <div className={`mt-2 flex items-center gap-1 text-[11px] font-medium ${toneColor}`}>
          <TrendIcon className="w-3.5 h-3.5 shrink-0" />
          <span className="truncate">{comparison}</span>
        </div>
      )}
    </div>
  );
}
