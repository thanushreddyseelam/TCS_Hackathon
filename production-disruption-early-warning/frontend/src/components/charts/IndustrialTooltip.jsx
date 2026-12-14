import React from 'react';

export default function IndustrialTooltip({ active, payload, label, suffix = '' }) {
  if (!active || !payload || !payload.length) return null;
  return (
    <div className="bg-[#111A23]/95 backdrop-blur-md border border-[#4A6075]/70 rounded px-3 py-2 text-xs shadow-[inset_0_1px_0_rgba(255,255,255,0.12),0_10px_24px_rgba(0,0,0,0.55)]">
      {label !== undefined && label !== null && (
        <div className="font-mono font-medium text-[#F1F5F9] border-b border-[#354452] pb-1 mb-1.5">
          {label}
        </div>
      )}
      <div className="space-y-1">
        {payload.map((item, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-[#A8B4C0]">
              <span
                className="w-2 h-2 rounded-sm shrink-0"
                style={{ backgroundColor: item.color || item.fill || '#5B91C9' }}
              />
              {item.name}
            </span>
            <span className="font-mono font-semibold text-[#F1F5F9] tabular-nums">
              {typeof item.value === 'number' ? item.value.toLocaleString() : item.value}
              {suffix}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
