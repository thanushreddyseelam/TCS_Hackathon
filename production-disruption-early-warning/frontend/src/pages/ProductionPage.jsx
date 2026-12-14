import React, { useEffect, useState } from 'react';
import { Clock, Layers, PackageCheck, Trash2 } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { ChartTooltip, KpiCard, LoadingState, SectionCard, formatCurrency } from '../components/ui';

export default function ProductionPage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.getProductionOverview().then(setData);
  }, []);

  if (!data) return <LoadingState label="Loading production intelligence..." />;

  const { summary, lines, bottlenecks } = data;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Planned vs Actual Output"
          value={`${summary.total_actual_units.toLocaleString()}`}
          subtitle={`Planned: ${summary.total_planned_units.toLocaleString()} (${summary.production_efficiency_pct}%)`}
          icon={PackageCheck}
          accent="cyan"
        />
        <KpiCard
          title="Average Line OEE"
          value={`${summary.avg_oee_pct}%`}
          subtitle="Availability × Performance × Quality"
          icon={Layers}
          accent="emerald"
        />
        <KpiCard
          title="Unplanned Downtime"
          value={`${summary.unplanned_downtime_hours.toLocaleString()} hrs`}
          subtitle={`Planned Maint: ${summary.planned_downtime_hours.toLocaleString()} hrs`}
          icon={Clock}
          accent="rose"
        />
        <KpiCard
          title="Scrap & Rework Cost"
          value={formatCurrency(summary.total_copq_usd)}
          subtitle={`Scrap: ${summary.total_scrap_units.toLocaleString()} | Rework: ${summary.total_rework_units.toLocaleString()}`}
          icon={Trash2}
          accent="amber"
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <SectionCard
          title="OEE Factor Decomposition (Lowest 10 Lines)"
          subtitle="Availability, Performance, and Quality % across constrained production lines"
          className="xl:col-span-7"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={lines.slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="line_id" stroke="#94a3b8" fontSize={10} tickLine={false} />
                <YAxis stroke="#94a3b8" fontSize={11} domain={[0, 100]} tickLine={false} />
                <Tooltip content={<ChartTooltip unitSuffix="%" />} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="availability_pct" name="Availability %" fill="#22d3ee" radius={[3, 3, 0, 0]} />
                <Bar dataKey="performance_pct" name="Performance %" fill="#6366f1" radius={[3, 3, 0, 0]} />
                <Bar dataKey="quality_pct" name="Quality %" fill="#10b981" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Top Bottleneck Stations"
          subtitle="Average utilisation % with 95% saturation alert threshold"
          className="xl:col-span-5"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bottlenecks.slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="line_id" stroke="#94a3b8" fontSize={10} tickLine={false} />
                <YAxis stroke="#94a3b8" fontSize={11} domain={[80, 100]} tickLine={false} />
                <Tooltip content={<ChartTooltip unitSuffix="%" />} />
                <ReferenceLine y={95} stroke="#f43f5e" strokeDasharray="4 4" />
                <Bar dataKey="avg_utilisation" name="Bottleneck Utilisation %" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      <SectionCard
        title="Line-by-Line Production & OEE Breakdown"
        subtitle="Sorted by lowest OEE to highlight underperforming lines"
      >
        <div className="overflow-x-auto max-h-80">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-400 uppercase border-b border-slate-800 sticky top-0 bg-slate-900">
              <tr>
                <th className="py-2 px-2">Line</th>
                <th className="py-2 px-2">Product Family</th>
                <th className="py-2 px-2">Actual / Planned</th>
                <th className="py-2 px-2">Eff %</th>
                <th className="py-2 px-2">OEE %</th>
                <th className="py-2 px-2">Unplanned DT</th>
                <th className="py-2 px-2">Scrap / Rework</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {lines.map((l) => (
                <tr key={l.line_id} className="hover:bg-slate-800/40 transition-colors">
                  <td className="py-2 px-2 font-semibold text-cyan-300">{l.line_id}</td>
                  <td className="py-2 px-2 text-slate-300">{l.product_family}</td>
                  <td className="py-2 px-2 font-mono text-slate-200 tabular-nums">
                    {l.actual_qty.toLocaleString()} / {l.planned_qty.toLocaleString()}
                  </td>
                  <td className="py-2 px-2 tabular-nums">{l.efficiency_pct}%</td>
                  <td className="py-2 px-2 tabular-nums">
                    <span className={l.oee_pct < 63 ? 'text-rose-400 font-semibold' : 'text-emerald-400 font-semibold'}>
                      {l.oee_pct}%
                    </span>
                  </td>
                  <td className="py-2 px-2 text-amber-300 font-mono tabular-nums">{l.unplanned_downtime_hours}h</td>
                  <td className="py-2 px-2 text-slate-300 font-mono tabular-nums">
                    {l.scrap_units} / {l.rework_units}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
