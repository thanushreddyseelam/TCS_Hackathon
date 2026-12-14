import React from 'react';

const BADGE_MAP = {
  CRITICAL: 'bg-[#C65353]/15 text-[#E58A8A] border-[#C65353]/50',
  HIGH: 'bg-[#D99A32]/15 text-[#E8B862] border-[#D99A32]/50',
  WARNING: 'bg-[#D99A32]/15 text-[#E8B862] border-[#D99A32]/50',
  MEDIUM: 'bg-[#D99A32]/15 text-[#E8B862] border-[#D99A32]/45',
  MAINTENANCE: 'bg-[#5B91C9]/15 text-[#8AB4E0] border-[#5B91C9]/50',
  'IN PROGRESS': 'bg-[#5B91C9]/15 text-[#8AB4E0] border-[#5B91C9]/50',
  ACKNOWLEDGED: 'bg-[#5B91C9]/15 text-[#8AB4E0] border-[#5B91C9]/50',
  OPERATIONAL: 'bg-[#22A06B]/15 text-[#52C493] border-[#22A06B]/50',
  COMPLETED: 'bg-[#22A06B]/15 text-[#52C493] border-[#22A06B]/50',
  RESOLVED: 'bg-[#22A06B]/15 text-[#52C493] border-[#22A06B]/50',
  LOW: 'bg-[#22A06B]/15 text-[#52C493] border-[#22A06B]/50',
  PENDING: 'bg-[#2D3D4B] text-[#A8B4C0] border-[#354452]',
  ACTIVE: 'bg-[#C65353]/15 text-[#E58A8A] border-[#C65353]/50',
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
