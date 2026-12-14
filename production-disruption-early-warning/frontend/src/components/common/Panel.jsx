import React from 'react';

export default function Panel({ title, subtitle, action, children, className = '' }) {
  return (
    <section className={`relative overflow-hidden gloss-panel rounded-md p-4 ${className}`}>
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-white/25 to-transparent"
      />
      {(title || action) && (
        <header className="flex flex-wrap items-center justify-between gap-3 pb-3 mb-3 border-b border-[#354452]/80">
          <div>
            <h2 className="text-sm font-semibold text-[#F1F5F9] tracking-tight">{title}</h2>
            {subtitle && <p className="text-xs text-[#A8B4C0] mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
