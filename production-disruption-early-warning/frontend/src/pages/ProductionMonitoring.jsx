import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowUpDown, ChevronLeft, ChevronRight, Search } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatNumber, formatTimestamp, getMachineOperationalStatus } from '../utils/formatters';

const PAGE_SIZE = 12;

export default function ProductionMonitoring({ selectedPlant, selectedLine, dateRange, refreshTick }) {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [lineFilter, setLineFilter] = useState(selectedLine !== 'ALL' ? selectedLine : 'ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('risk_score');
  const [sortDir, setSortDir] = useState('desc');
  const [page, setPage] = useState(1);

  React.useEffect(() => {
    setLineFilter(selectedLine !== 'ALL' ? selectedLine : 'ALL');
    setPage(1);
  }, [selectedLine, selectedPlant]);

  const { data: machinesData, loading: mLoading, error: mError, reload } = useApiData(
    () => api.getMachines({ limit: 100 }),
    [refreshTick]
  );
  const { data: prodData, loading: pLoading } = useApiData(
    () =>
      api.getProductionOverview({
        plant_id: selectedPlant !== 'ALL' ? selectedPlant : undefined,
        line_id: selectedLine !== 'ALL' ? selectedLine : undefined,
        date_range: dateRange,
      }),
    [selectedPlant, selectedLine, dateRange, refreshTick]
  );
  const { data: predData } = useApiData(() => api.getPredictions(), [refreshTick]);

  const rows = useMemo(() => {
    const out = [];
    const predMap = new Map((predData?.line_predictions || []).map((p) => [p.line_id, p]));

    // 1. Line-level production assets from MFG-005 (have genuine targets, actuals, efficiency, downtime, defects)
    for (const l of prodData?.lines || []) {
      const pred = predMap.get(l.line_id);
      const riskScore = pred ? pred.operational_risk_score : l.oee_pct < 60 ? 68 : 32;
      const status =
        riskScore >= 75 ? 'Critical' : riskScore >= 50 || l.oee_pct < 62 ? 'Warning' : 'Operational';
      out.push({
        id: `LINE_${l.line_id}`,
        machine_id: `MFG_${l.line_id}`,
        is_machine_clickable: false,
        production_line: l.line_id,
        status,
        production_target: l.planned_qty,
        actual_production: l.actual_qty,
        efficiency_pct: l.efficiency_pct,
        downtime_hours: l.unplanned_downtime_hours,
        defect_count: l.scrap_units + l.rework_units,
        risk_score: riskScore,
        last_updated: pred?.shift_date || 'Historical Shift',
      });
    }

    // 2. Telemetry machines from Microsoft PdM (100 machines; line targets are N/A to avoid fabricating factory joins)
    for (const m of machinesData?.machines || []) {
      out.push({
        id: m.machine_id,
        machine_id: m.machine_id,
        is_machine_clickable: true,
        production_line: `Telemetry (${m.model})`,
        status: getMachineOperationalStatus(m),
        production_target: null,
        actual_production: null,
        efficiency_pct: m.machine_health_index,
        downtime_hours: null,
        defect_count: m.error_count_48h,
        risk_score: m.risk_score,
        last_updated: m.latest_timestamp,
      });
    }
    return out;
  }, [machinesData, prodData, predData]);

  if ((mLoading || pLoading) && rows.length === 0) {
    return <LoadingState message="Loading production monitoring fleet..." />;
  }
  if (mError) return <ErrorState message={mError} onRetry={reload} />;

  const uniqueLines = Array.from(new Set(rows.map((r) => r.production_line))).sort();

  const filtered = rows.filter((r) => {
    const q = search.trim().toLowerCase();
    const matchQ =
      !q ||
      r.machine_id.toLowerCase().includes(q) ||
      r.production_line.toLowerCase().includes(q);
    const matchLine = lineFilter === 'ALL' || r.production_line === lineFilter;
    const matchStatus = statusFilter === 'ALL' || r.status === statusFilter;
    return matchQ && matchLine && matchStatus;
  });

  const sorted = [...filtered].sort((a, b) => {
    const av = a[sortBy] ?? -1;
    const bv = b[sortBy] ?? -1;
    if (typeof av === 'string' && typeof bv === 'string') {
      return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
    }
    return sortDir === 'asc' ? Number(av) - Number(bv) : Number(bv) - Number(av);
  });

  const totalPages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageRows = sorted.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const toggleSort = (col) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir('desc');
    }
    setPage(1);
  };

  const columns = [
    ['machine_id', 'Machine ID'],
    ['production_line', 'Production Line'],
    ['status', 'Current Status'],
    ['production_target', 'Prod. Target'],
    ['actual_production', 'Actual Prod.'],
    ['efficiency_pct', 'Efficiency / Health'],
    ['downtime_hours', 'Downtime (h)'],
    ['defect_count', 'Defects / Errors'],
    ['risk_score', 'Risk Score'],
    ['last_updated', 'Last Updated'],
  ];

  return (
    <Panel
      title="Production & Fleet Monitoring Console"
      subtitle="Click any telemetry machine (MS_M*) to inspect sensor trends, or filter production lines (MFG-005)"
      action={
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#A8B4C0] absolute left-2.5 top-2" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search machine or line..."
              className="bg-[#17212B] border border-[#354452] rounded pl-8 pr-3 py-1.5 text-[#F1F5F9] focus:outline-none focus:border-[#5B91C9]"
            />
          </div>

          <select
            value={lineFilter}
            onChange={(e) => {
              setLineFilter(e.target.value);
              setPage(1);
            }}
            className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 text-[#F1F5F9]"
          >
            <option value="ALL">All Lines & Groups</option>
            {uniqueLines.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 text-[#F1F5F9]"
          >
            <option value="ALL">All Statuses</option>
            <option value="Operational">Operational</option>
            <option value="Warning">Warning</option>
            <option value="Critical">Critical</option>
            <option value="Maintenance">Maintenance</option>
          </select>
        </div>
      }
    >
      {pageRows.length === 0 ? (
        <EmptyState title="No matching machines or lines" description="Clear search or filter criteria to inspect all records." />
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
                <tr>
                  {columns.map(([key, label]) => (
                    <th key={key} className="py-2.5 px-2.5 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => toggleSort(key)}
                        className="inline-flex items-center gap-1 hover:text-[#F1F5F9]"
                      >
                        {label}
                        <ArrowUpDown className="w-3 h-3 opacity-60" />
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#354452]">
                {pageRows.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => {
                      if (r.is_machine_clickable) navigate(`/machines/${r.machine_id}`);
                    }}
                    className={`${
                      r.is_machine_clickable ? 'cursor-pointer hover:bg-[#2D3D4B]' : 'hover:bg-[#2D3D4B]/50'
                    }`}
                  >
                    <td className="py-2 px-2.5 font-mono font-semibold text-[#5B91C9]">{r.machine_id}</td>
                    <td className="py-2 px-2.5 text-[#F1F5F9]">{r.production_line}</td>
                    <td className="py-2 px-2.5">
                      <StatusBadge value={r.status} />
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[#A8B4C0]">
                      {r.production_target !== null ? formatNumber(r.production_target) : '—'}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[#F1F5F9]">
                      {r.actual_production !== null ? formatNumber(r.actual_production) : '—'}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[#F1F5F9]">{r.efficiency_pct}%</td>
                    <td className="py-2 px-2.5 font-mono text-[#D99A32]">
                      {r.downtime_hours !== null ? `${r.downtime_hours}h` : '—'}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[#F1F5F9]">{r.defect_count}</td>
                    <td className="py-2 px-2.5 font-mono font-semibold text-[#F1F5F9]">{r.risk_score}</td>
                    <td className="py-2 px-2.5 font-mono text-[#A8B4C0]">{formatTimestamp(r.last_updated)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-3 pt-3 border-t border-[#354452] flex flex-wrap items-center justify-between gap-2 text-xs text-[#A8B4C0]">
            <span>
              Showing {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, sorted.length)} of{' '}
              {sorted.length} records
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="p-1.5 rounded bg-[#2D3D4B] border border-[#354452] disabled:opacity-40 text-[#F1F5F9]"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </button>
              <span className="font-mono px-2">
                Page {safePage} / {totalPages}
              </span>
              <button
                type="button"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="p-1.5 rounded bg-[#2D3D4B] border border-[#354452] disabled:opacity-40 text-[#F1F5F9]"
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </>
      )}
    </Panel>
  );
}
