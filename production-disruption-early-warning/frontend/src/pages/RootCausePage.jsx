import React, { useEffect, useState } from 'react';
import { BrainCircuit, Check, Info } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { ChartTooltip, LoadingState, RiskBadge, SectionCard } from '../components/ui';

export default function RootCausePage() {
  const [evalData, setEvalData] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState({
    mode: 'machine_telemetry',
    entity_id: 'MS_M015',
    volt: 196,
    rotate: 410,
    pressure: 118,
    vibration: 62,
    hours_since_last_maint: 540,
    error_count_24h: 2,
    error_count_48h: 3,
  });

  useEffect(() => {
    api.getModelEvaluation().then(setEvalData);
    api.analyzePrediction(form).then(setAnalysis);
  }, []);

  const runAnalysis = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await api.analyzePrediction(form);
      setAnalysis(res);
    } finally {
      setSubmitting(false);
    }
  };

  if (!evalData) return <LoadingState label="Loading Explainable AI & ML benchmarks..." />;

  const shapChartData = (analysis?.root_cause_analysis?.shap_top_features || []).map((f) => ({
    feature: f.feature,
    contribution: Number(f.shap_contribution),
  }));

  // Best-per-task comparison chart data
  const bestByTask = Object.values(
    evalData.model_comparison.reduce((acc, row) => {
      const prev = acc[row.task];
      if (!prev || Number(row.roc_auc) > Number(prev.roc_auc)) {
        acc[row.task] = {
          task: row.task.replace(/_/g, ' ').replace('machine failure ', '').replace('prediction', '').trim(),
          roc_auc_pct: Math.round(Number(row.roc_auc) * 1000) / 10,
          f1_pct: Math.round(Number(row.f1_score) * 1000) / 10,
          accuracy_pct: Math.round(Number(row.accuracy) * 1000) / 10,
        };
      }
      return acc;
    }, {})
  );

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <SectionCard
          title="Interactive XAI Root Cause Analyzer"
          subtitle="Run live ML inference + SHAP contribution breakdown on telemetry conditions"
          className="xl:col-span-5"
        >
          <form onSubmit={runAnalysis} className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <label className="space-y-1">
                <span className="text-slate-400">Machine / Line ID</span>
                <input
                  value={form.entity_id}
                  onChange={(e) => setForm({ ...form, entity_id: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </label>
              <label className="space-y-1">
                <span className="text-slate-400">Hours Since Maint.</span>
                <input
                  type="number"
                  value={form.hours_since_last_maint}
                  onChange={(e) => setForm({ ...form, hours_since_last_maint: Number(e.target.value) })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </label>
              <label className="space-y-1">
                <span className="text-slate-400">Voltage (V)</span>
                <input
                  type="number"
                  value={form.volt}
                  onChange={(e) => setForm({ ...form, volt: Number(e.target.value) })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </label>
              <label className="space-y-1">
                <span className="text-slate-400">Vibration (RMS)</span>
                <input
                  type="number"
                  value={form.vibration}
                  onChange={(e) => setForm({ ...form, vibration: Number(e.target.value) })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </label>
              <label className="space-y-1">
                <span className="text-slate-400">Errors (24h)</span>
                <input
                  type="number"
                  value={form.error_count_24h}
                  onChange={(e) => setForm({ ...form, error_count_24h: Number(e.target.value) })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </label>
              <label className="space-y-1">
                <span className="text-slate-400">Pressure</span>
                <input
                  type="number"
                  value={form.pressure}
                  onChange={(e) => setForm({ ...form, pressure: Number(e.target.value) })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </label>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-60 text-slate-950 font-semibold transition-colors"
            >
              {submitting ? 'Computing SHAP Attribution...' : 'Compute SHAP Root Cause & Risk Score'}
            </button>
          </form>

          {analysis && (
            <div className="mt-4 bg-slate-950/80 border border-slate-800 rounded-xl p-3.5 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-200 flex items-center gap-1.5">
                  <BrainCircuit className="w-4 h-4 text-cyan-400" /> {analysis.model_used}
                </span>
                <RiskBadge level={analysis.risk_profile.risk_level} />
              </div>
              <p className="text-slate-300 leading-relaxed">{analysis.root_cause_analysis.summary_explanation}</p>
              {analysis.root_cause_analysis.verified_threshold_breaches?.length > 0 && (
                <div className="pt-1 space-y-1">
                  <span className="text-[11px] font-semibold uppercase text-rose-300">
                    Verified Threshold Breaches
                  </span>
                  {analysis.root_cause_analysis.verified_threshold_breaches.map((b, idx) => (
                    <div key={idx} className="flex items-center gap-1.5 text-rose-200">
                      <Check className="w-3 h-3 text-rose-400 shrink-0" /> {b}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="SHAP Feature Attribution Breakdown"
          subtitle="Diverging impact: red increases failure risk, green reduces risk"
          className="xl:col-span-7"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={shapChartData} layout="vertical" margin={{ left: 30, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                <XAxis type="number" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis type="category" dataKey="feature" stroke="#cbd5e1" fontSize={11} width={155} tickLine={false} />
                <Tooltip content={<ChartTooltip />} />
                <ReferenceLine x={0} stroke="#64748b" />
                <Bar dataKey="contribution" name="SHAP Impact" radius={[4, 4, 4, 4]} barSize={18}>
                  {shapChartData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.contribution >= 0 ? '#f43f5e' : '#10b981'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-[11px] text-slate-400 mt-2 flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5 text-cyan-400" />
            SHAP values distinguish probable statistical contributors from verified physical root causes.
          </p>
        </SectionCard>
      </div>

      <SectionCard
        title="Model Performance Overview Across All 5 Tasks"
        subtitle="Out-of-time chronological splits for time-series tasks and stratified split for AI4I"
      >
        <div className="h-64 mb-6">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={bestByTask}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis dataKey="task" stroke="#94a3b8" fontSize={11} tickLine={false} />
              <YAxis stroke="#94a3b8" fontSize={11} domain={[0, 100]} tickLine={false} />
              <Tooltip content={<ChartTooltip unitSuffix="%" />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="roc_auc_pct" name="ROC-AUC %" fill="#6366f1" radius={[4, 4, 0, 0]} />
              <Bar dataKey="accuracy_pct" name="Accuracy %" fill="#22d3ee" radius={[4, 4, 0, 0]} />
              <Bar dataKey="f1_pct" name="F1-Score %" fill="#10b981" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-400 uppercase border-b border-slate-800">
              <tr>
                <th className="py-2 px-2">Task</th>
                <th className="py-2 px-2">Algorithm</th>
                <th className="py-2 px-2">Accuracy</th>
                <th className="py-2 px-2">Precision</th>
                <th className="py-2 px-2">Recall</th>
                <th className="py-2 px-2">F1</th>
                <th className="py-2 px-2">ROC-AUC</th>
                <th className="py-2 px-2">FPR</th>
                <th className="py-2 px-2">Lead Time (h)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {evalData.model_comparison.map((row, idx) => (
                <tr key={idx} className="hover:bg-slate-800/40 transition-colors">
                  <td className="py-2 px-2 font-medium text-cyan-300">{row.task}</td>
                  <td className="py-2 px-2 text-slate-200">{row.algorithm}</td>
                  <td className="py-2 px-2 font-mono tabular-nums">{row.accuracy}</td>
                  <td className="py-2 px-2 font-mono tabular-nums">{row.precision}</td>
                  <td className="py-2 px-2 font-mono tabular-nums">{row.recall}</td>
                  <td className="py-2 px-2 font-mono font-semibold text-emerald-300 tabular-nums">{row.f1_score}</td>
                  <td className="py-2 px-2 font-mono text-indigo-300 tabular-nums">{row.roc_auc}</td>
                  <td className="py-2 px-2 font-mono tabular-nums">{row.false_alarm_rate}</td>
                  <td className="py-2 px-2 font-mono tabular-nums">{row.mean_lead_time_hours}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
