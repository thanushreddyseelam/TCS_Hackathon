import React from 'react';

const BADGE_MAP = {
  CRITICAL: 'bg-gradient-to-b from-[#C65353]/30 to-[#C65353]/15 text-[#F2A2A2] border-[#C65353]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  HIGH: 'bg-gradient-to-b from-[#D99A32]/30 to-[#D99A32]/15 text-[#F1CA7E] border-[#D99A32]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  WARNING: 'bg-gradient-to-b from-[#D99A32]/30 to-[#D99A32]/15 text-[#F1CA7E] border-[#D99A32]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  MEDIUM: 'bg-gradient-to-b from-[#D99A32]/25 to-[#D99A32]/12 text-[#F1CA7E] border-[#D99A32]/50 shadow-[inset_0_1px_0_rgba(255,255,255,0.12)]',
  MAINTENANCE: 'bg-gradient-to-b from-[#5B91C9]/30 to-[#5B91C9]/15 text-[#9EC4EB] border-[#5B91C9]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  'IN PROGRESS': 'bg-gradient-to-b from-[#5B91C9]/30 to-[#5B91C9]/15 text-[#9EC4EB] border-[#5B91C9]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  ACKNOWLEDGED: 'bg-gradient-to-b from-[#5B91C9]/30 to-[#5B91C9]/15 text-[#9EC4EB] border-[#5B91C9]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  OPERATIONAL: 'bg-gradient-to-b from-[#22A06B]/30 to-[#22A06B]/15 text-[#67D4A4] border-[#22A06B]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  COMPLETED: 'bg-gradient-to-b from-[#22A06B]/30 to-[#22A06B]/15 text-[#67D4A4] border-[#22A06B]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  RESOLVED: 'bg-gradient-to-b from-[#22A06B]/30 to-[#22A06B]/15 text-[#67D4A4] border-[#22A06B]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  LOW: 'bg-gradient-to-b from-[#22A06B]/30 to-[#22A06B]/15 text-[#67D4A4] border-[#22A06B]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
  PENDING: 'bg-gradient-to-b from-[#2D3D4B] to-[#23313E] text-[#A8B4C0] border-[#354452] shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]',
  ACTIVE: 'bg-gradient-to-b from-[#C65353]/30 to-[#C65353]/15 text-[#F2A2A2] border-[#C65353]/60 shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]',
};

export default function StatusBadge({ value }) {
  const label = String(value || 'LOW').trim();
  const key = label.toUpperCase();
  const cls = BADGE_MAP[key] || 'bg-[#2D3D4B] text-[#A8B4C0] border-[#354452]';
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium border tracking-wide uppercase ${cls}`}
    >
      {label}
    </span>
  );
}
