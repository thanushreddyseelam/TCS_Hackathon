import React, { useEffect, useState } from 'react';
import { ClipboardCheck, Clock, ShieldCheck, Users } from 'lucide-react';
import { api } from '../api/client';
import { LoadingState, RiskBadge, SectionCard, formatCurrency } from '../components/ui';

export default function RecommendationsPage() {
  const [recs, setRecs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [priorityFilter, setPriorityFilter] = useState('ALL');

  useEffect(() => {
    api.getRecommendations().then((res) => {
      setRecs(res.recommendations || []);
      setLoading(false);
    });
  }, []);

  if (loading) return <LoadingState label="Generating prioritized preventive actions..." />;

  const filtered = recs.filter((r) => priorityFilter === 'ALL' || r.priority === priorityFilter);

  return (
    <SectionCard
      title="AI Preventive Recommendations"
      subtitle="Deterministic operational & safety playbooks triggered by active ML risk indicators"
      action={
        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="ALL">All Priorities</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
      }
    >
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filtered.map((rec) => (
          <div
            key={rec.action_id}
            className="bg-slate-950/75 border border-slate-800 rounded-xl p-4 flex flex-col justify-between gap-3"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-mono text-cyan-300 flex items-center gap-1.5">
                  <ClipboardCheck className="w-3.5 h-3.5" /> {rec.entity_id} • {rec.category}
                </span>
                <RiskBadge level={rec.priority} />
              </div>
              <h4 className="text-sm font-semibold text-slate-100">{rec.title}</h4>
              <p className="text-xs text-slate-300 leading-relaxed">{rec.description}</p>
              <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-lg px-3 py-2 text-xs text-emerald-200 flex items-start gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>
                  <strong>Expected Benefit:</strong> {rec.expected_benefit}
                </span>
              </div>
            </div>

            <div className="pt-2 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
              <span className="flex items-center gap-1">
                <Users className="w-3.5 h-3.5 text-slate-400" /> {rec.responsible_team}
              </span>
              <span className="flex items-center gap-1 text-amber-300 font-medium">
                <Clock className="w-3.5 h-3.5" /> {rec.recommended_deadline} • {formatCurrency(rec.estimated_financial_impact_usd)} at risk
              </span>
            </div>
          </div>
        ))}
      </div>
    </SectionCard>
  );
}
