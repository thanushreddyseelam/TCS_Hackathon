import React from 'react';
import { Server } from 'lucide-react';
import { ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatNumber } from '../utils/formatters';

export default function Settings({
  autoRefreshMs,
  onAutoRefreshChange,
  selectedPlant,
  selectedLine,
  onResetFilters,
}) {
  const { data: health, loading, error, reload } = useApiData(() => api.getHealth(), []);

  if (loading && !health) return <LoadingState message="Checking backend service & ML model registry..." />;
  if (error) return <ErrorState message={error} onRetry={reload} />;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel
          title="System & Polling Preferences"
          subtitle="Control room refresh cadence and active workspace filter defaults"
        >
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between border-b border-[#354452] pb-3">
              <div>
                <div className="font-medium text-[#F1F5F9]">Dashboard Auto-Refresh Interval</div>
                <div className="text-[#A8B4C0]">Controls background polling across overview and alerts</div>
              </div>
              <select
                value={autoRefreshMs}
                onChange={(e) => onAutoRefreshChange(Number(e.target.value))}
                className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 text-[#F1F5F9]"
              >
                <option value={0}>Manual Only</option>
                <option value={15000}>Every 15 Seconds</option>
                <option value={30000}>Every 30 Seconds</option>
                <option value={60000}>Every 60 Seconds</option>
              </select>
            </div>

            <div className="flex items-center justify-between border-b border-[#354452] pb-3">
              <div>
                <div className="font-medium text-[#F1F5F9]">Active Top-Bar Scope</div>
                <div className="font-mono text-[#A8B4C0]">
                  Plant: {selectedPlant} • Line: {selectedLine}
                </div>
              </div>
              <button
                type="button"
                onClick={onResetFilters}
                className="px-3 py-1.5 rounded bg-[#2D3D4B] hover:bg-[#354452] border border-[#354452] text-[#F1F5F9]"
              >
                Reset to All Plants
              </button>
            </div>

            <div className="flex items-center justify-between">
              <div>
                <div className="font-medium text-[#F1F5F9]">Backend API Base URL</div>
                <div className="font-mono text-[#A8B4C0]">
                  {import.meta.env.VITE_API_BASE_URL || '/api (proxied to http://127.0.0.1:8000)'}
                </div>
              </div>
              <StatusBadge value={health?.status || 'healthy'} />
            </div>
          </div>
        </Panel>

        <Panel
          title="Backend Health & Loaded ML Registry"
          subtitle="Live status reported by GET /api/health"
        >
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between bg-[#17212B] border border-[#354452] rounded p-3">
              <div className="flex items-center gap-2">
                <Server className="w-4 h-4 text-[#22A06B]" />
                <span className="font-medium text-[#F1F5F9]">{health?.app_name}</span>
              </div>
              <span className="font-mono text-[#A8B4C0]">v{health?.version}</span>
            </div>

            <div>
              <div className="text-[11px] font-semibold uppercase text-[#A8B4C0] mb-1.5">
                Active Serialized ML Models
              </div>
              <div className="divide-y divide-[#354452] bg-[#17212B] border border-[#354452] rounded">
                {Object.entries(health?.models_loaded || {}).map(([k, v]) => (
                  <div key={k} className="px-3 py-2 flex justify-between font-mono">
                    <span className="text-[#F1F5F9]">{k}</span>
                    <span className="text-[#5B91C9]">{v}</span>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="text-[11px] font-semibold uppercase text-[#A8B4C0] mb-1.5">
                In-Memory Record Counts
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {Object.entries(health?.dataset_counts || {}).map(([k, v]) => (
                  <div key={k} className="bg-[#17212B] border border-[#354452] rounded p-2">
                    <div className="text-[10px] text-[#A8B4C0] truncate">{k}</div>
                    <div className="font-mono font-semibold text-[#F1F5F9]">{formatNumber(v)}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Panel>
      </div>
    </div>
  );
}
