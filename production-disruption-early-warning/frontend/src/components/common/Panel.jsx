import React from 'react';

export default function Panel({ title, subtitle, action, children, className = '' }) {
  return (
    <section className={`bg-[#253442] border border-[#354452] rounded-md p-4 ${className}`}>
      {(title || action) && (
        <header className="flex flex-wrap items-center justify-between gap-3 pb-3 mb-3 border-b border-[#354452]">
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
