import React, { useEffect, useState } from 'react';
import { Boxes, Truck, Users } from 'lucide-react';
import { api } from '../api/client';
import { KpiCard, LoadingState, SectionCard, formatCurrency } from '../components/ui';

export default function MaterialWorkforcePage() {
  const [inv, setInv] = useState(null);
  const [wf, setWf] = useState(null);
  const [shortageOnly, setShortageOnly] = useState(false);

  useEffect(() => {
    api.getInventory(shortageOnly).then(setInv);
    api.getWorkforce(shortageOnly).then(setWf);
  }, [shortageOnly]);

  if (!inv || !wf) return <LoadingState label="Loading material inventory & workforce schedules..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-indigo-500/10 border border-indigo-500/30 rounded-xl px-4 py-2.5 text-xs text-indigo-200">
        <span>
          <strong>Synthetic Operational Layer (is_synthetic=True):</strong> Material inventory, supplier delays, and shift schedules anchored to MFG-005 plants & lines.
        </span>
        <label className="inline-flex items-center gap-2 cursor-pointer font-medium">
          <input
            type="checkbox"
            checked={shortageOnly}
            onChange={(e) => setShortageOnly(e.target.checked)}
            className="rounded border-slate-600 bg-slate-900 text-cyan-500"
          />
          Show Shortages / Constraints Only
        </label>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Material Shortage Warnings"
          value={`${inv.summary.shortage_warnings} / ${inv.summary.total_skus_tracked}`}
          subtitle={`Est. Shortage Cost: ${formatCurrency(inv.summary.estimated_shortage_cost_usd)}`}
          icon={Boxes}
          accent="rose"
        />
        <KpiCard
          title="Avg Supplier Reliability"
          value={`${inv.summary.avg_supplier_reliability_pct}%`}
          subtitle={`${inv.suppliers.length} active suppliers monitored`}
          icon={Truck}
          accent="amber"
        />
        <KpiCard
          title="Workforce Availability"
          value={`${wf.summary.availability_pct}%`}
          subtitle={`${wf.summary.available_workforce_total.toLocaleString()} / ${wf.summary.planned_workforce_total.toLocaleString()} operators`}
          icon={Users}
          accent="cyan"
        />
        <KpiCard
          title="Constrained Shifts"
          value={wf.summary.constrained_shifts}
          subtitle={`Absenteeism: ${wf.summary.total_absenteeism} | Overtime: ${wf.summary.total_overtime_hours}h`}
          icon={Users}
          accent="indigo"
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <SectionCard
          title="Material Stock & Supplier Delay Monitor"
          subtitle="Available vs required shift quantity with delivery delay warnings"
        >
          <div className="overflow-x-auto max-h-96">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-slate-800 sticky top-0 bg-slate-900">
                <tr>
                  <th className="py-2 px-2">Material</th>
                  <th className="py-2 px-2">Line</th>
                  <th className="py-2 px-2">Avail / Req</th>
                  <th className="py-2 px-2">Delay</th>
                  <th className="py-2 px-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {inv.items.map((item) => (
                  <tr key={item.inventory_record_id} className="hover:bg-slate-800/40">
                    <td className="py-2 px-2">
                      <div className="font-semibold text-slate-200">{item.material_name}</div>
                      <div className="text-[11px] text-slate-400">{item.supplier_id} • {item.material_category}</div>
                    </td>
                    <td className="py-2 px-2 text-cyan-300">{item.production_line_id}</td>
                    <td className="py-2 px-2 font-mono">
                      {item.available_quantity} / {item.required_quantity}
                    </td>
                    <td className="py-2 px-2 text-amber-300">{item.delivery_delay_days}d</td>
                    <td className="py-2 px-2">
                      {item.material_shortage_flag === 1 ? (
                        <span className="px-2 py-0.5 rounded-full text-[11px] bg-rose-500/15 text-rose-300 border border-rose-500/30">
                          SHORTAGE
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full text-[11px] bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                          OK
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        <SectionCard
          title="Workforce & Shift Constraints"
          subtitle="Planned vs available operators, absenteeism, and overtime hours by line"
        >
          <div className="overflow-x-auto max-h-96">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-slate-800 sticky top-0 bg-slate-900">
                <tr>
                  <th className="py-2 px-2">Line / Shift</th>
                  <th className="py-2 px-2">Avail / Plan</th>
                  <th className="py-2 px-2">Absent</th>
                  <th className="py-2 px-2">Overtime</th>
                  <th className="py-2 px-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {wf.schedules.map((s) => (
                  <tr key={s.schedule_id} className="hover:bg-slate-800/40">
                    <td className="py-2 px-2">
                      <div className="font-semibold text-cyan-300">{s.production_line_id}</div>
                      <div className="text-[11px] text-slate-400">{s.shift_id}</div>
                    </td>
                    <td className="py-2 px-2 font-mono">
                      {s.available_workforce} / {s.planned_workforce}
                    </td>
                    <td className="py-2 px-2 text-rose-300">{s.absenteeism_count}</td>
                    <td className="py-2 px-2 text-amber-300">{s.overtime_hours}h</td>
                    <td className="py-2 px-2">
                      {s.workforce_shortage_flag === 1 ? (
                        <span className="px-2 py-0.5 rounded-full text-[11px] bg-orange-500/15 text-orange-300 border border-orange-500/30">
                          CONSTRAINED
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full text-[11px] bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                          STAFFED
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
