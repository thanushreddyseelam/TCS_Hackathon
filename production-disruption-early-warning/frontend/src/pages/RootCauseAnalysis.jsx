import React, { useEffect, useState } from 'react';
import { Check, Info } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import IndustrialTooltip from '../components/charts/IndustrialTooltip';
import { ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';

export default function RootCauseAnalysis({ refreshTick }) {
  const { data: machinesData } = useApiData(() => api.getMachines({ limit: 50 }), [refreshTick]);
  const { data: evalData, loading: evalLoading, error: evalError, reload } = useApiData(
    () => api.getModelEvaluation(),
    [refreshTick]
  );

  const [selectedMachineId, setSelectedMachineId] = useState('MS_M015');
  const [machineDetail, setMachineDetail] = useState(null);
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
    api.getMachineDetail(selectedMachineId).then((res) => {
      setMachineDetail(res);
    }).catch(() => {});
  }, [selectedMachineId]);

  useEffect(() => {
    api.analyzePrediction(form).then(setAnalysis).catch(() => {});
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

  if (evalLoading && !evalData) return <LoadingState message="Loading SHAP & feature importance analytics..." />;
  if (evalError) return <ErrorState message={evalError} onRetry={reload} />;

  const shapChartData = (analysis?.root_cause_analysis?.shap_top_features || []).map((f) => ({
    feature: f.feature,
    contribution: Number(f.shap_contribution),
  }));

  const taskImportance = (evalData?.feature_importance || [])
    .filter((f) => f.task === 'machine_failure_microsoft_24h')
    .slice(0, 8)
    .map((f) => ({
      feature: f.feature,
      importance_pct: Math.round(Number(f.importance) * 1000) / 10,
    }));

  const rc = analysis?.root_cause_analysis;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <Panel
          title="Prediction Diagnostics & Sensor Inputs"
          subtitle="Evaluate probable contributing factors via trained ML models & SHAP attribution"
          className="xl:col-span-5"
        >
          <form onSubmit={runAnalysis} className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2.5">
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Target Asset</span>
                <select
                  value={selectedMachineId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setSelectedMachineId(id);
                    const found = (machinesData?.machines || []).find((m) => m.machine_id === id);
                    if (found) {
                      setForm({
                        ...form,
                        entity_id: id,
                        volt: found.volt,
                        rotate: found.rotate,
                        pressure: found.pressure,
                        vibration: found.vibration,
                        hours_since_last_maint: found.hours_since_last_maint,
                        error_count_48h: found.error_count_48h,
                      });
                    }
                  }}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                >
                  {(machinesData?.machines || []).map((m) => (
                    <option key={m.machine_id} value={m.machine_id}>
                      {m.machine_id} (Risk {m.risk_score})
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Hours Since Maint.</span>
                <input
                  type="number"
                  value={form.hours_since_last_maint}
                  onChange={(e) => setForm({ ...form, hours_since_last_maint: Number(e.target.value) })}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Voltage (V)</span>
                <input
                  type="number"
                  value={form.volt}
                  onChange={(e) => setForm({ ...form, volt: Number(e.target.value) })}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Vibration (RMS)</span>
                <input
                  type="number"
                  value={form.vibration}
                  onChange={(e) => setForm({ ...form, vibration: Number(e.target.value) })}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Pressure (bar)</span>
                <input
                  type="number"
                  value={form.pressure}
                  onChange={(e) => setForm({ ...form, pressure: Number(e.target.value) })}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[#A8B4C0]">Errors (24h)</span>
                <input
                  type="number"
                  value={form.error_count_24h}
                  onChange={(e) => setForm({ ...form, error_count_24h: Number(e.target.value) })}
                  className="w-full bg-[#17212B] border border-[#354452] rounded px-2.5 py-1.5 font-mono text-[#F1F5F9]"
                />
              </label>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2 rounded bg-[#5B91C9] hover:bg-[#4A7EB3] disabled:opacity-50 text-[#F1F5F9] font-semibold"
            >
              {submitting ? 'Computing Attribution...' : 'Run Root Cause Attribution'}
            </button>
          </form>

          {analysis && (
            <div className="mt-4 space-y-3 text-xs">
              <div className="bg-[#17212B] border border-[#354452] rounded p-3 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#F1F5F9]">
                    Model: <span className="font-mono text-[#5B91C9]">{analysis.model_used}</span>
                  </span>
                  <StatusBadge value={analysis.risk_profile.risk_level} />
                </div>
                <div className="font-mono text-[#A8B4C0]">
                  Predicted Failure Prob: {(analysis.risk_profile.ml_predicted_probability * 100).toFixed(1)}% • Risk Score:{' '}
                  {analysis.risk_profile.operational_risk_score}/100
                </div>
                <p className="text-[#F1F5F9] pt-1 leading-relaxed">{rc?.summary_explanation}</p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div className="bg-[#17212B] border border-[#354452] rounded p-2.5 space-y-1">
                  <div className="text-[11px] font-semibold uppercase text-[#D99A32]">
                    Model-Identified Contributing Factors
                  </div>
                  {(rc?.probable_contributing_factors || []).length === 0 ? (
                    <p className="text-[#A8B4C0]">No elevated drivers detected.</p>
                  ) : (
                    rc.probable_contributing_factors.map((f, idx) => (
                      <div key={idx} className="text-[#F1F5F9]">
                        • {f.factor}
                      </div>
                    ))
                  )}
                </div>

                <div className="bg-[#17212B] border border-[#354452] rounded p-2.5 space-y-1">
                  <div className="text-[11px] font-semibold uppercase text-[#C65353]">
                    Confirmed Operational Threshold Breaches
                  </div>
                  {(rc?.verified_threshold_breaches || []).length === 0 ? (
                    <p className="text-[#A8B4C0]">No verified physical threshold breaches.</p>
                  ) : (
                    rc.verified_threshold_breaches.map((b, idx) => (
                      <div key={idx} className="flex items-start gap-1 text-[#F1F5F9]">
                        <Check className="w-3.5 h-3.5 text-[#C65353] shrink-0 mt-0.5" />
                        <span>{b}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}
        </Panel>

        <div className="xl:col-span-7 space-y-4">
          <Panel
            title="SHAP Feature Attribution (Local Explanation)"
            subtitle="Horizontal bar attribution: red increases predicted failure risk, green lowers risk"
          >
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={shapChartData} layout="vertical" margin={{ left: 30, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#354452" horizontal={false} />
                  <XAxis type="number" stroke="#A8B4C0" fontSize={11} tickLine={false} />
                  <YAxis type="category" dataKey="feature" stroke="#F1F5F9" fontSize={11} width={155} tickLine={false} />
                  <Tooltip content={<IndustrialTooltip />} />
                  <ReferenceLine x={0} stroke="#A8B4C0" />
                  <Bar dataKey="contribution" name="SHAP Value" barSize={16} radius={[2, 2, 2, 2]}>
                    {shapChartData.map((entry, idx) => (
                      <Cell key={idx} fill={entry.contribution >= 0 ? '#C65353' : '#22A06B'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="text-[11px] text-[#A8B4C0] mt-2 flex items-center gap-1.5">
              <Info className="w-3.5 h-3.5 text-[#5B91C9]" />
              Statistical feature attributions indicate probable contributors and are separated from confirmed operational root causes.
            </p>
          </Panel>

          <Panel
            title="Global Feature Importance & Historical Observations"
            subtitle="Top 8 predictors for Microsoft PdM 24h failure RandomForest + recent asset log"
          >
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={taskImportance} layout="vertical" margin={{ left: 20, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#354452" horizontal={false} />
                    <XAxis type="number" stroke="#A8B4C0" fontSize={10} tickLine={false} />
                    <YAxis type="category" dataKey="feature" stroke="#F1F5F9" fontSize={10} width={135} tickLine={false} />
                    <Tooltip content={<IndustrialTooltip suffix="%" />} />
                    <Bar dataKey="importance_pct" name="Importance %" fill="#5B91C9" barSize={12} radius={[0, 2, 2, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="bg-[#17212B] border border-[#354452] rounded p-3 text-xs space-y-2 max-h-48 overflow-y-auto">
                <div className="font-semibold text-[#F1F5F9]">
                  Historical Observations ({selectedMachineId})
                </div>
                {(machineDetail?.error_history || []).slice(-4).map((e, i) => (
                  <div key={i} className="flex justify-between font-mono text-[#D99A32]">
                    <span>{e.datetime}</span>
                    <span>{e.errorID}</span>
                  </div>
                ))}
                {(machineDetail?.maintenance_history || []).slice(-4).map((m, i) => (
                  <div key={i} className="flex justify-between font-mono text-[#A8B4C0]">
                    <span>{m.datetime}</span>
                    <span>Maint: {m.comp}</span>
                  </div>
                ))}
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <Panel
        title="ML Model Evaluation Benchmarks"
        subtitle="Chronological out-of-time evaluation for time-series models and stratified 80/20 split for AI4I"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
              <tr>
                <th className="py-2 px-2.5">Task</th>
                <th className="py-2 px-2.5">Algorithm</th>
                <th className="py-2 px-2.5">Accuracy</th>
                <th className="py-2 px-2.5">Precision</th>
                <th className="py-2 px-2.5">Recall</th>
                <th className="py-2 px-2.5">F1-Score</th>
                <th className="py-2 px-2.5">ROC-AUC</th>
                <th className="py-2 px-2.5">Lead Time (h)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#354452]">
              {(evalData?.model_comparison || []).map((r, idx) => (
                <tr key={idx} className="hover:bg-[#2D3D4B]/50">
                  <td className="py-2 px-2.5 font-mono text-[#5B91C9]">{r.task}</td>
                  <td className="py-2 px-2.5 text-[#F1F5F9] font-medium">{r.algorithm}</td>
                  <td className="py-2 px-2.5 font-mono">{r.accuracy}</td>
                  <td className="py-2 px-2.5 font-mono">{r.precision}</td>
                  <td className="py-2 px-2.5 font-mono">{r.recall}</td>
                  <td className="py-2 px-2.5 font-mono text-[#22A06B] font-semibold">{r.f1_score}</td>
                  <td className="py-2 px-2.5 font-mono text-[#F1F5F9]">{r.roc_auc}</td>
                  <td className="py-2 px-2.5 font-mono text-[#A8B4C0]">{r.mean_lead_time_hours}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
