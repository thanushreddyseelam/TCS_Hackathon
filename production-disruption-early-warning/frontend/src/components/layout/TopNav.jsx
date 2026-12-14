import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell, ChevronRight, Menu, RefreshCw, User } from 'lucide-react';

export default function TopNav({
  pageTitle,
  plants = [],
  lines = [],
  selectedPlant,
  selectedLine,
  dateRange,
  onPlantChange,
  onLineChange,
  onDateRangeChange,
  activeAlertCount = 0,
  onRefresh,
  onOpenMobileMenu,
}) {
  const navigate = useNavigate();

  return (
    <header className="gloss-chrome border-b border-[#354452] px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="lg:hidden p-1.5 rounded gloss-control text-[#F1F5F9]"
          aria-label="Open navigation menu"
        >
          <Menu className="w-4 h-4" />
        </button>

        <div>
          <div className="flex items-center gap-1.5 text-[11px] text-[#A8B4C0]">
            <Link to="/" className="hover:text-[#F1F5F9]">
              Plant Operations
            </Link>
            <ChevronRight className="w-3 h-3" />
            <span className="text-[#5B91C9] font-medium">{pageTitle}</span>
          </div>
          <h1 className="text-sm font-semibold text-[#F1F5F9] tracking-tight">{pageTitle}</h1>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <select
          aria-label="Select plant"
          value={selectedPlant}
          onChange={(e) => onPlantChange(e.target.value)}
          className="gloss-control rounded px-2.5 py-1.5 text-[#F1F5F9] focus:outline-none focus:border-[#5B91C9]"
        >
          <option value="ALL" className="bg-[#17212B]">All Plants ({plants.length || 10})</option>
          {plants.map((p) => (
            <option key={p} value={p} className="bg-[#17212B]">
              {p}
            </option>
          ))}
        </select>

        <select
          aria-label="Select production line"
          value={selectedLine}
          onChange={(e) => onLineChange(e.target.value)}
          className="gloss-control rounded px-2.5 py-1.5 text-[#F1F5F9] focus:outline-none focus:border-[#5B91C9]"
        >
          <option value="ALL" className="bg-[#17212B]">All Lines ({lines.length || 36})</option>
          {lines.map((l) => (
            <option key={l} value={l} className="bg-[#17212B]">
              {l}
            </option>
          ))}
        </select>

        <select
          aria-label="Select date range"
          value={dateRange}
          onChange={(e) => onDateRangeChange(e.target.value)}
          className="gloss-control rounded px-2.5 py-1.5 text-[#F1F5F9] focus:outline-none focus:border-[#5B91C9]"
        >
          <option value="24h" className="bg-[#17212B]">Last 24 Hours</option>
          <option value="7d" className="bg-[#17212B]">Last 7 Days</option>
          <option value="30d" className="bg-[#17212B]">Last 30 Days</option>
          <option value="12m" className="bg-[#17212B]">Last 12 Months</option>
        </select>

        <button
          type="button"
          onClick={onRefresh}
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded gloss-control text-[#F1F5F9]"
          title="Refresh operational data"
        >
          <RefreshCw className="w-3.5 h-3.5 text-[#A8B4C0]" />
          <span className="hidden sm:inline">Refresh</span>
        </button>

        <button
          type="button"
          onClick={() => navigate('/alerts')}
          className="relative p-1.5 rounded gloss-control text-[#F1F5F9]"
          title="View active disruption alerts"
        >
          <Bell className="w-4 h-4 text-[#A8B4C0]" />
          {activeAlertCount > 0 && (
            <span className="absolute -top-1 -right-1 px-1 rounded bg-[#C65353] text-[#F1F5F9] font-mono text-[9px] leading-tight">
              {activeAlertCount}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => navigate('/settings')}
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded gloss-control text-[#F1F5F9]"
          title="Plant Operations Manager Settings"
        >
          <User className="w-3.5 h-3.5 text-[#5B91C9]" />
          <span className="hidden md:inline text-[#A8B4C0]">Ops Lead</span>
        </button>
      </div>
    </header>
  );
}
