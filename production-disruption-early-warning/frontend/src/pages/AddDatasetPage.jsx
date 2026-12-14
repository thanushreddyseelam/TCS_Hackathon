import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Sparkles,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import {
  Area,
  AreaChart,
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
import { ChartTooltip, KpiCard, LoadingState, RiskBadge, SectionCard, formatCurrency } from '../components/ui';

const RISK_COLORS = {
  LOW: '#10b981',
  MEDIUM: '#f59e0b',
  HIGH: '#f97316',
  CRITICAL: '#f43f5e',
};

export default function AddDatasetPage() {
  const [datasets, setDatasets] = useState([]);
  const [activeAnalysis, setActiveAnalysis] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [datasetName, setDatasetName] = useState('');
  const [isSynthetic, setIsSynthetic] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState(null);

  const refreshList = async (selectId = null) => {
    const res = await api.listUploadedDatasets();
    const list = res.datasets || [];
    setDatasets(list);
    const targetId = selectId || (list[0] && list[0].dataset_id);
    if (targetId) {
      setLoadingDetail(true);
      const detail = await api.getUploadedDataset(targetId);
      setActiveAnalysis(detail);
      setLoadingDetail(false);
    } else {
      setActiveAnalysis(null);
    }
  };

  useEffect(() => {
    refreshList().catch((err) => setError(err.message));
  }, []);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Please select a .csv file to upload.');
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const analysis = await api.uploadDataset(selectedFile, datasetName, isSynthetic);
      setActiveAnalysis(analysis);
      setSelectedFile(null);
      setDatasetName('');
      await refreshList(analysis.dataset_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleQuickSampleUpload = async () => {
    setUploading(true);
    setError(null);
    try {
      const resp = await fetch('/api/datasets/sample-template');
      const csvText = await resp.text();
      const file = new File([csvText], 'sample_manufacturing_telemetry.csv', { type: 'text/csv' });
      const analysis = await api.uploadDataset(file, 'Sample Plant Telemetry Batch', true);
      setActiveAnalysis(analysis);
      await refreshList(analysis.dataset_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleSelectDataset = async (id) => {
    setLoadingDetail(true);
    setError(null);
    try {
      const detail = await api.getUploadedDataset(id);
      setActiveAnalysis(detail);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleDelete = async (id) => {
    await api.deleteUploadedDataset(id);
    await refreshList();
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <SectionCard
          title="Add Custom Manufacturing Dataset (.CSV)"
          subtitle="Upload any machine telemetry, AI4I-style process, or line KPI CSV — the platform auto-inspects, maps columns, runs ML/anomaly models, and updates analytics below"
          className="xl:col-span-7"
          action={
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleQuickSampleUpload}
                disabled={uploading}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-500/20 hover:bg-indigo-500/30 text-indigo-200 border border-indigo-500/40 text-xs font-medium"
              >
                <Sparkles className="w-3.5 h-3.5" /> Try Sample Upload
              </button>
              <a
                href="/api/datasets/sample-template"
                download="sample_manufacturing_telemetry.csv"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs"
              >
                <Download className="w-3.5 h-3.5" /> Template CSV
              </a>
            </div>
          }
        >
          <form onSubmit={handleUpload} className="space-y-4 text-xs">
            <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-700 hover:border-cyan-500/60 rounded-xl p-6 cursor-pointer bg-slate-950/60 transition-colors">
              <UploadCloud className="w-8 h-8 text-cyan-400 mb-2" />
              <span className="text-sm font-medium text-slate-200">
                {selectedFile ? selectedFile.name : 'Click to select a manufacturing CSV file'}
              </span>
              <span className="text-[11px] text-slate-400 mt-1">
                Supports comma/semicolon/tab delimited CSVs with telemetry, process, or line KPI columns
              </span>
              <input
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              />
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
              <input
                value={datasetName}
                onChange={(e) => setDatasetName(e.target.value)}
                placeholder="Optional dataset label (e.g. Plant B Press Line)"
                className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-100"
              />
              <label className="inline-flex items-center gap-2 text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={isSynthetic}
                  onChange={(e) => setIsSynthetic(e.target.checked)}
                  className="accent-cyan-400"
                />
                Mark uploaded records as synthetic / test data
              </label>
            </div>

            {error && (
              <div className="bg-rose-500/15 border border-rose-500/40 text-rose-200 px-3 py-2 rounded-lg">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={uploading}
              className="w-full py-2.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 text-slate-950 font-semibold transition-colors"
            >
              {uploading ? 'Inspecting, Mapping & Scoring Dataset...' : 'Upload & Analyze Dataset'}
            </button>
          </form>
        </SectionCard>

        <SectionCard
          title="Uploaded Datasets Library"
          subtitle="Select any uploaded dataset to dynamically switch the analytics view below"
          className="xl:col-span-5"
        >
          {datasets.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-400">
              No custom datasets uploaded yet. Upload a CSV or click <strong>Try Sample Upload</strong>.
            </div>
          ) : (
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {datasets.map((d) => {
                const isSelected = activeAnalysis?.dataset_id === d.dataset_id;
                return (
                  <div
                    key={d.dataset_id}
                    onClick={() => handleSelectDataset(d.dataset_id)}
                    className={`p-3 rounded-xl border cursor-pointer flex items-center justify-between gap-2 text-xs transition-colors ${
                      isSelected
                        ? 'bg-cyan-500/15 border-cyan-500/50'
                        : 'bg-slate-950/70 border-slate-800 hover:border-slate-700'
                    }`}
                  >
                    <div>
                      <div className="font-semibold text-slate-100 flex items-center gap-1.5">
                        <FileSpreadsheet className="w-3.5 h-3.5 text-cyan-400" />
                        {d.dataset_name}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        {d.row_count} rows × {d.column_count} cols • Avg Risk {d.average_risk_score}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <RiskBadge level={d.peak_risk_level} />
                      <button
                        type="button"
                        onClick={(ev) => {
                          ev.stopPropagation();
                          handleDelete(d.dataset_id);
                        }}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800"
                        title="Delete uploaded dataset"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </SectionCard>
      </div>

      {loadingDetail && <LoadingState label="Loading dataset analysis..." />}

      {activeAnalysis && !loadingDetail && (
        <div className="space-y-6">
          <div className="bg-slate-900/80 border border-cyan-500/30 rounded-xl px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
            <span className="text-slate-200">
              Showing live analytics for <strong className="text-cyan-300">{activeAnalysis.dataset_name}</strong>{' '}
              • Scoring Engine: <strong className="text-emerald-300">{activeAnalysis.ml_scoring_engine}</strong>
            </span>
            {activeAnalysis.is_synthetic && (
              <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-200 border border-amber-500/30">
                Marked Synthetic / Custom Data
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiCard
              title="Dataset Volume & Quality"
              value={`${activeAnalysis.inspection.row_count} × ${activeAnalysis.inspection.column_count}`}
              subtitle={`Missing: ${activeAnalysis.inspection.total_missing_cells} • Dups: ${activeAnalysis.inspection.duplicate_rows} • Outliers: ${activeAnalysis.inspection.iqr_outliers_total}`}
              icon={FileSpreadsheet}
              accent="cyan"
            />
            <KpiCard
              title="Average / Peak Risk"
              value={`${activeAnalysis.summary.average_risk_score} / ${activeAnalysis.summary.peak_risk_score}`}
              subtitle="Operational Risk Score (0–100)"
              icon={AlertTriangle}
              accent={activeAnalysis.summary.peak_risk_score >= 60 ? 'rose' : 'amber'}
              badge={<RiskBadge level={activeAnalysis.summary.peak_risk_level} />}
            />
            <KpiCard
              title="High-Risk & Anomalies"
              value={`${activeAnalysis.summary.high_or_critical_count} / ${activeAnalysis.summary.anomalies_detected}`}
              subtitle="High/Critical rows • IsolationForest anomalies"
              icon={CheckCircle2}
              accent="rose"
            />
            <KpiCard
              title="Top-10 Est. Risk Impact"
              value={formatCurrency(activeAnalysis.summary.top_10_estimated_impact_usd)}
              subtitle="Transparent downtime & scrap estimate"
              icon={Sparkles}
              accent="indigo"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <SectionCard
              title="Record Risk & Sensor Trajectory"
              subtitle="Operational risk score and top detected numeric signals across uploaded records"
              className="lg:col-span-8"
            >
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={activeAnalysis.chart_series}>
                    <defs>
                      <linearGradient id="customRiskGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.4} />
                        <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                    <XAxis dataKey="label" stroke="#94a3b8" fontSize={10} tickLine={false} />
                    <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
                    <Tooltip content={<ChartTooltip />} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <ReferenceLine y={60} stroke="#f97316" strokeDasharray="3 3" strokeOpacity={0.5} />
                    <Area type="monotone" dataKey="risk_score" name="Risk Score" stroke="#f43f5e" fill="url(#customRiskGrad)" strokeWidth={2.5} />
                    {(activeAnalysis.chart_numeric_columns || []).map((col, idx) => (
                      <Area
                        key={col}
                        type="monotone"
                        dataKey={col}
                        stroke={['#22d3ee', '#a78bfa', '#10b981'][idx % 3]}
                        fill="none"
                        strokeWidth={1.8}
                      />
                    ))}
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </SectionCard>

            <SectionCard
              title="Risk Level Distribution"
              subtitle="Count of records in each risk tier"
              className="lg:col-span-4"
            >
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={activeAnalysis.risk_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="level" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#f1f5f9' }}
                    />
                    <Bar dataKey="count" name="Records" radius={[4, 4, 0, 0]}>
                      {activeAnalysis.risk_distribution.map((entry, idx) => (
                        <Cell key={idx} fill={RISK_COLORS[entry.level] || '#0ea5e9'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </SectionCard>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            <SectionCard
              title="Top High-Risk Records in Uploaded Dataset"
              subtitle="Ranked by Operational Risk Score and ML/Anomaly probability"
              className="xl:col-span-7"
            >
              <div className="overflow-x-auto max-h-80">
                <table className="w-full text-xs text-left">
                  <thead className="text-slate-400 uppercase border-b border-slate-800 sticky top-0 bg-slate-900">
                    <tr>
                      <th className="py-2 px-2">Entity</th>
                      <th className="py-2 px-2">Timestamp</th>
                      <th className="py-2 px-2">ML Prob</th>
                      <th className="py-2 px-2">Risk</th>
                      <th className="py-2 px-2">Est. Impact</th>
                      <th className="py-2 px-2">Top Contributing Driver</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {activeAnalysis.top_risk_records.map((r) => (
                      <tr key={r.row_index} className="hover:bg-slate-800/40">
                        <td className="py-2 px-2 font-semibold text-cyan-300">
                          {r.entity_id}
                          {r.anomaly_flag && (
                            <span className="ml-1 text-[10px] px-1 py-0.5 rounded bg-rose-500/20 text-rose-300">
                              ANOM
                            </span>
                          )}
                        </td>
                        <td className="py-2 px-2 text-slate-400">{r.timestamp}</td>
                        <td className="py-2 px-2 font-mono">{(r.ml_probability * 100).toFixed(1)}%</td>
                        <td className="py-2 px-2 flex items-center gap-1.5">
                          <span className="font-mono font-semibold">{r.risk_score}</span>
                          <RiskBadge level={r.risk_level} />
                        </td>
                        <td className="py-2 px-2 text-amber-300">{formatCurrency(r.estimated_impact_usd)}</td>
                        <td className="py-2 px-2 text-slate-300">{r.top_driver}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </SectionCard>

            <SectionCard
              title="Auto-Mapped Schema & Preventive Recommendations"
              subtitle="Canonical field mappings and triggered operational playbooks"
              className="xl:col-span-5"
            >
              <div className="space-y-4 text-xs">
                <div>
                  <div className="font-semibold text-slate-200 mb-1.5">Canonical Column Mapping</div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(activeAnalysis.canonical_mapping || {}).map(([canon, orig]) => (
                      <span
                        key={canon}
                        className="px-2 py-0.5 rounded bg-slate-950 border border-slate-700 text-slate-300"
                      >
                        <strong className="text-cyan-300">{canon}</strong> ← {orig}
                      </span>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="font-semibold text-slate-200 mb-1.5">Triggered Preventive Actions</div>
                  <div className="space-y-2 max-h-52 overflow-y-auto">
                    {activeAnalysis.recommendations.map((rec) => (
                      <div
                        key={rec.action_id}
                        className="bg-slate-950/80 border border-slate-800 rounded-lg p-2.5 space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-100">{rec.title}</span>
                          <RiskBadge level={rec.priority} />
                        </div>
                        <p className="text-slate-400">{rec.description}</p>
                        <div className="text-[11px] text-emerald-300">
                          {rec.responsible_team} • {rec.recommended_deadline}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </SectionCard>
          </div>
        </div>
      )}
    </div>
  );
}
