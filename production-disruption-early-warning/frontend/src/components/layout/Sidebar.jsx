import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  BrainCircuit,
  ClipboardCheck,
  Cpu,
  Database,
  DollarSign,
  LayoutDashboard,
  Radar,
  Settings,
  Sliders,
} from 'lucide-react';

export const NAV_ROUTES = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/production', label: 'Production Monitoring', icon: BarChart3 },
  { to: '/machines', label: 'Machine Health', icon: Cpu },
  { to: '/anomaly-detection', label: 'Anomaly Detection', icon: Radar },
  { to: '/alerts', label: 'Disruption Alerts', icon: AlertTriangle, showBadge: true },
  { to: '/root-cause', label: 'Root Cause Analysis', icon: BrainCircuit },
  { to: '/business-impact', label: 'Business Impact', icon: DollarSign },
  { to: '/recommendations', label: 'Recommendations', icon: ClipboardCheck },
  { to: '/simulator', label: 'Scenario Simulator', icon: Sliders },
  { to: '/data-management', label: 'Data Management', icon: Database },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function Sidebar({ activeAlertCount = 0, mobileOpen, onClose }) {
  return (
    <aside
      className={`${
        mobileOpen ? 'fixed inset-y-0 left-0 z-40 flex' : 'hidden'
      } lg:flex w-60 shrink-0 flex-col gloss-chrome border-r border-[#354452] select-none`}
    >
      <div className="px-4 py-3.5 border-b border-[#354452] flex items-center gap-2.5">
        <div className="w-8 h-8 rounded gloss-control flex items-center justify-center">
          <Activity className="w-4 h-4 text-[#5B91C9]" />
        </div>
        <div className="min-w-0">
          <div className="text-sm font-semibold text-[#F1F5F9] tracking-tight truncate">
            AegisMfg Control
          </div>
          <div className="text-[11px] text-[#A8B4C0] truncate">
            Disruption Early Warning
          </div>
        </div>
      </div>

      <nav className="flex-1 px-2.5 py-3 space-y-1 overflow-y-auto">
        {NAV_ROUTES.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center justify-between px-3 py-2 rounded text-xs font-medium transition-all ${
                  isActive
                    ? 'bg-gradient-to-r from-[#2D3D4B]/95 to-[#253442]/80 text-[#F1F5F9] border-l-2 border-[#5B91C9] shadow-[inset_0_1px_0_rgba(255,255,255,0.12)]'
                    : 'text-[#A8B4C0] hover:text-[#F1F5F9] hover:bg-[#1D2B38]/80'
                }`
              }
            >
              <span className="flex items-center gap-2.5 truncate">
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </span>
              {item.showBadge && activeAlertCount > 0 && (
                <span className="px-1.5 py-0.5 rounded bg-[#C65353]/25 text-[#F2A2A2] border border-[#C65353]/50 font-mono text-[10px] shadow-[inset_0_1px_0_rgba(255,255,255,0.12)]">
                  {activeAlertCount}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="px-4 py-3 border-t border-[#354452] text-[11px] text-[#A8B4C0]">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-[#22A06B] shadow-[0_0_6px_rgba(34,160,107,0.7)]" />
          <span>Control Room Connected</span>
        </div>
        <div className="mt-1 font-mono text-[10px] text-[#A8B4C0]/80">
          ML Engine v1.0 • Port 8000
        </div>
      </div>
    </aside>
  );
}
