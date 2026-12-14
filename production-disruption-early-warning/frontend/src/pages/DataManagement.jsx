import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, Download, FileSpreadsheet, Radar, Trash2, UploadCloud } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import IndustrialTooltip from '../components/charts/IndustrialTooltip';
import { EmptyState, ErrorState, LoadingState } from '../components/common/DataStates';
import Panel from '../components/common/Panel';
import StatusBadge from '../components/common/StatusBadge';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatCurrency, formatNumber, formatTimestamp } from '../utils/formatters';

export default function DataManagement({ refreshTick }) {
  const navigate = useNavigate();
  const { data: catalogData, loading, error, reload } = useApiData(
    () => api.getDatasetsCatalog(),
    [refreshTick]
  );
  const { data: demoData } = useApiData(() => api.getDemoPipelineOverview(), [refreshTick]);

  const [selectedFile, setSelectedFile] = useState(null);
  const [datasetName, setDatasetName] = useState('');
  const [isSynthetic, setIsSynthetic] = useState(true);
  const [showDataAdvisor, setShowDataAdvisor] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [uploadSuccess, setUploadSuccess] = useState(null);
  const [activeUploadAnalysis, setActiveUploadAnalysis] = useState(null);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setUploadError('Please choose a .csv file first.');
      return;
    }
    setUploading(true);
    setUploadError(null);
    setUploadSuccess(null);
    try {
      const res = await api.uploadDataset(selectedFile, datasetName, isSynthetic);
      setActiveUploadAnalysis(res);
      setUploadSuccess(`Checked "${res.dataset_name}" (${res.inspection.row_count} rows). Results are ready below.`);
      setSelectedFile(null);
      setDatasetName('');
      await reload();
    } catch (err) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleQuickSample = async () => {
    setUploading(true);
    setUploadError(null);
    setUploadSuccess(null);
    try {
      const csvText = await api.getSampleTemplateText();
      const file = new File([csvText], 'sample_manufacturing_telemetry.csv', { type: 'text/csv' });
      const res = await api.uploadDataset(file, 'Sample Plant CSV', true);
      setActiveUploadAnalysis(res);
      setUploadSuccess(`Sample CSV checked (${res.inspection.row_count} rows). See summary and improvements below.`);
      await reload();
    } catch (err) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleInspectUploaded = async (datasetId) => {
    const detail = await api.getUploadedDataset(datasetId);
    setActiveUploadAnalysis(detail);
  };

  const handleDeleteUploaded = async (datasetId) => {
    await api.deleteUploadedDataset(datasetId);
    if (activeUploadAnalysis?.dataset_id === datasetId) {
      setActiveUploadAnalysis(null);
    }
    await reload();
  };

  if (loading && !catalogData) return <LoadingState message="Loading datasets..." />;
  if (error) return <ErrorState message={error} onRetry={reload} />;

  const datasets = catalogData?.datasets || [];
  const changesList = activeUploadAnalysis?.data_changes_needed || [];
  const mustFixCount = changesList.filter((c) => c.severity === 'REQUIRED').length;
  const improveCount = changesList.filter((c) => c.severity === 'RECOMMENDED').length;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <Panel
          title="All Datasets (Easy View)"
          subtitle="Built-in public datasets, clean integrated data, and your uploaded CSV files"
          className="xl:col-span-7"
        >
          {datasets.length === 0 ? (
            <EmptyState title="No datasets found" />
          ) : (
            <div className="overflow-x-auto max-h-96">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452] sticky top-0">
                  <tr>
                    <th className="py-2 px-2.5">File / Dataset Name</th>
                    <th className="py-2 px-2.5">Source</th>
                    <th className="py-2 px-2.5">Rows</th>
                    <th className="py-2 px-2.5">Cols</th>
                    <th className="py-2 px-2.5">Data Quality</th>
                    <th className="py-2 px-2.5">Status</th>
                    <th className="py-2 px-2.5">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#354452]">
                  {datasets.map((d) => (
                    <tr key={d.dataset_id} className="hover:bg-[#2D3D4B]/50">
                      <td className="py-2 px-2.5 font-mono text-[#F1F5F9] font-medium">
                        {d.dataset_name}
                      </td>
                      <td className="py-2 px-2.5 text-[#A8B4C0]">{d.data_source}</td>
                      <td className="py-2 px-2.5 font-mono text-[#F1F5F9]">{formatNumber(d.record_count)}</td>
                      <td className="py-2 px-2.5 font-mono text-[#A8B4C0]">{d.column_count}</td>
                      <td className="py-2 px-2.5 text-[#22A06B]">{d.data_quality_status}</td>
                      <td className="py-2 px-2.5 text-[#5B91C9]">{d.processing_status}</td>
                      <td className="py-2 px-2.5 whitespace-nowrap">
                        {d.is_uploaded ? (
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => handleInspectUploaded(d.dataset_id)}
                              className="px-2 py-0.5 rounded bg-[#2D3D4B] border border-[#354452] text-[#5B91C9] text-[11px]"
                            >
                              Open
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteUploaded(d.dataset_id)}
                              className="p-1 rounded bg-[#2D3D4B] border border-[#354452] text-[#C65353]"
                              title="Delete file"
                            >
                              <Trash2 className="w-3 h-3" />
                            </button>
                          </div>
                        ) : (
                          <span className="text-[11px] text-[#A8B4C0]">Ready</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel
          title="Upload Custom Dataset (.CSV)"
          subtitle="Upload your CSV to get instant risk analysis, data changes needed, and recommended actions"
          className="xl:col-span-5"
          action={
            <div className="flex gap-2 text-xs">
              <button
                type="button"
                disabled={uploading}
                onClick={handleQuickSample}
                className="px-2.5 py-1 rounded bg-[#2D3D4B] hover:bg-[#354452] border border-[#354452] text-[#5B91C9] font-medium"
              >
                Try Sample Upload
              </button>
              <a
                href="/api/datasets/sample-template"
                download="sample_manufacturing_telemetry.csv"
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#17212B] border border-[#354452] text-[#A8B4C0] hover:text-[#F1F5F9]"
              >
                <Download className="w-3 h-3" /> Sample CSV
              </a>
            </div>
          }
        >
          <form onSubmit={handleUpload} className="space-y-3 text-xs">
            <label className="flex flex-col items-center justify-center border border-dashed border-[#354452] hover:border-[#5B91C9] rounded p-5 cursor-pointer bg-[#17212B]">
              <UploadCloud className="w-6 h-6 text-[#5B91C9] mb-1.5" />
              <span className="font-medium text-[#F1F5F9]">
                {selectedFile ? selectedFile.name : 'Click here to select a CSV file'}
              </span>
              <span className="text-[11px] text-[#A8B4C0] mt-0.5">
                Works with machine telemetry, process readings, or shift line data
              </span>
              <input
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              />
            </label>

            <input
              value={datasetName}
              onChange={(e) => setDatasetName(e.target.value)}
              placeholder="Give a name (optional, e.g. Pune Plant Line 2)"
              className="w-full bg-[#17212B] border border-[#354452] rounded px-3 py-1.5 text-[#F1F5F9]"
            />

            <div className="space-y-1.5">
              <label className="flex items-center gap-2 text-[#A8B4C0] cursor-pointer">
                <input
                  type="checkbox"
                  checked={isSynthetic}
                  onChange={(e) => setIsSynthetic(e.target.checked)}
                  className="accent-[#5B91C9]"
                />
                Mark as test / synthetic data
              </label>
              <label className="flex items-center gap-2 text-[#F1F5F9] cursor-pointer">
                <input
                  type="checkbox"
                  checked={showDataAdvisor}
                  onChange={(e) => setShowDataAdvisor(e.target.checked)}
                  className="accent-[#5B91C9]"
                />
                Show data improvements needed &amp; recommended actions
              </label>
            </div>

            {uploadError && (
              <div className="bg-[#C65353]/15 border border-[#C65353]/50 text-[#E58A8A] px-3 py-2 rounded">
                {uploadError}
              </div>
            )}
            {uploadSuccess && (
              <div className="bg-[#22A06B]/15 border border-[#22A06B]/50 text-[#52C493] px-3 py-2 rounded flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                {uploadSuccess}
              </div>
            )}

            <button
              type="submit"
              disabled={uploading}
              className="w-full py-2 rounded bg-[#5B91C9] hover:bg-[#4A7EB3] disabled:opacity-50 text-[#F1F5F9] font-semibold"
            >
              {uploading ? 'Checking CSV & Running Models...' : 'Upload & Check Dataset'}
            </button>
          </form>
        </Panel>
      </div>

      {activeUploadAnalysis && (
        <Panel
          title={`Easy Data Analysis: ${activeUploadAnalysis.dataset_name}`}
          subtitle={`Checked by ${activeUploadAnalysis.ml_scoring_engine}`}
          action={
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => navigate(`/anomaly-detection?datasetId=${encodeURIComponent(activeUploadAnalysis.dataset_id)}`)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#5B91C9] hover:bg-[#4A7EB3] text-xs font-medium text-[#F1F5F9]"
              >
                <Radar className="w-3.5 h-3.5" /> Open Anomaly Timeline
              </button>
              <a
                href={`/api/datasets/${encodeURIComponent(activeUploadAnalysis.dataset_id)}/cleaned-csv`}
                download={`${activeUploadAnalysis.dataset_id}_cleaned.csv`}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#2D3D4B] hover:bg-[#354452] border border-[#354452] text-xs font-medium text-[#F1F5F9]"
              >
                <Download className="w-3.5 h-3.5 text-[#22A06B]" /> Download Cleaned CSV
              </a>
            </div>
          }
        >
          {/* Quick Summary Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 mb-4 text-xs">
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">Rows × Columns</div>
              <div className="font-mono text-sm font-bold text-[#F1F5F9] mt-0.5">
                {activeUploadAnalysis.inspection.row_count} × {activeUploadAnalysis.inspection.column_count}
              </div>
            </div>
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">Missing / Duplicates</div>
              <div className="font-mono text-sm font-bold text-[#22A06B] mt-0.5">
                {activeUploadAnalysis.inspection.total_missing_cells} / {activeUploadAnalysis.inspection.duplicate_rows}
              </div>
            </div>
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">Highest Risk Score</div>
              <div className="mt-0.5 flex items-center gap-1.5">
                <span className="font-mono text-sm font-bold text-[#F1F5F9]">
                  {activeUploadAnalysis.summary.peak_risk_score}
                </span>
                <StatusBadge value={activeUploadAnalysis.summary.peak_risk_level} />
              </div>
            </div>
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">Changes Needed</div>
              <div className="font-mono text-sm font-bold text-[#D99A32] mt-0.5">
                {mustFixCount} Must Fix • {improveCount} Improve
              </div>
            </div>
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">Est. Money at Risk</div>
              <div className="font-mono text-sm font-bold text-[#C65353] mt-0.5">
                {formatCurrency(activeUploadAnalysis.summary.top_10_estimated_impact_usd)}
              </div>
            </div>
          </div>

          {(activeUploadAnalysis.plain_summary || []).length > 0 && (
            <div className="bg-[#17212B] border border-[#354452] rounded p-3 mb-4 text-xs space-y-1">
              <div className="text-[11px] font-semibold uppercase text-[#5B91C9]">
                What This Data Shows (Simple Summary)
              </div>
              {activeUploadAnalysis.plain_summary.map((line, i) => (
                <div key={i} className="text-[#F1F5F9]">
                  • {line}
                </div>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 text-xs">
            <div className="lg:col-span-5 h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={activeUploadAnalysis.risk_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#354452" vertical={false} />
                  <XAxis dataKey="level" stroke="#A8B4C0" fontSize={11} tickLine={false} />
                  <YAxis stroke="#A8B4C0" fontSize={11} allowDecimals={false} tickLine={false} />
                  <Tooltip content={<IndustrialTooltip />} />
                  <Bar dataKey="count" name="Rows" fill="#5B91C9" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="lg:col-span-7 overflow-x-auto max-h-52">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
                  <tr>
                    <th className="py-2 px-2">Machine / Row</th>
                    <th className="py-2 px-2">Time</th>
                    <th className="py-2 px-2">Fail Chance</th>
                    <th className="py-2 px-2">Risk Score</th>
                    <th className="py-2 px-2">Est. Loss</th>
                    <th className="py-2 px-2">Main Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#354452]">
                  {activeUploadAnalysis.top_risk_records.slice(0, 10).map((r) => (
                    <tr key={r.row_index}>
                      <td className="py-1.5 px-2 font-mono text-[#5B91C9]">{r.entity_id}</td>
                      <td className="py-1.5 px-2 font-mono text-[#A8B4C0]">{r.timestamp}</td>
                      <td className="py-1.5 px-2 font-mono">{(r.ml_probability * 100).toFixed(1)}%</td>
                      <td className="py-1.5 px-2 flex items-center gap-1.5">
                        <span className="font-mono">{r.risk_score}</span>
                        <StatusBadge value={r.risk_level} />
                      </td>
                      <td className="py-1.5 px-2 font-mono text-[#D99A32]">{formatCurrency(r.estimated_impact_usd)}</td>
                      <td className="py-1.5 px-2 text-[#A8B4C0]">{r.top_driver}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {showDataAdvisor && (
            <div className="mt-4 pt-4 border-t border-[#354452] grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
              <div className="bg-[#17212B] border border-[#354452] rounded p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#F1F5F9]">
                    Data Improvements Needed (Fix Checklist)
                  </span>
                  <span className="font-mono text-[11px] text-[#5B91C9]">
                    {changesList.length} check(s)
                  </span>
                </div>

                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {changesList.map((chg, idx) => (
                    <div key={idx} className="border border-[#354452] bg-[#253442]/60 rounded p-2.5 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[#5B91C9] font-medium">{chg.column}</span>
                        <StatusBadge value={chg.severity} />
                      </div>
                      <div className="text-[#F1F5F9]">Problem: {chg.issue}</div>
                      <div className="text-[#22A06B]">What to do: {chg.recommended_change}</div>
                    </div>
                  ))}
                </div>

                {(activeUploadAnalysis.data_cleaning_summary || []).length > 0 && (
                  <div className="pt-2 border-t border-[#354452] space-y-1">
                    <div className="text-[11px] font-semibold uppercase text-[#A8B4C0]">
                      Already Cleaned by System
                    </div>
                    {activeUploadAnalysis.data_cleaning_summary.map((item, idx) => (
                      <div key={idx} className="text-[#22A06B]">
                        ✓ {item}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="bg-[#17212B] border border-[#354452] rounded p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#F1F5F9]">
                    Recommended Actions (For Plant Team)
                  </span>
                  <span className="font-mono text-[11px] text-[#D99A32]">
                    {(activeUploadAnalysis.recommendations || []).length} action(s)
                  </span>
                </div>

                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {(activeUploadAnalysis.recommendations || []).map((rec) => (
                    <div key={rec.action_id} className="border border-[#354452] bg-[#253442]/60 rounded p-2.5 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#F1F5F9]">{rec.title}</span>
                        <StatusBadge value={rec.priority} />
                      </div>
                      <div className="text-[#A8B4C0]">{rec.description}</div>
                      <div className="text-[11px] text-[#22A06B]">
                        Team: {rec.responsible_team} • When: {rec.recommended_deadline}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="pt-2 border-t border-[#354452]">
                  <div className="text-[11px] font-semibold uppercase text-[#A8B4C0] mb-1.5">
                    Matched Columns
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(activeUploadAnalysis.canonical_mapping || {}).map(([canon, orig]) => (
                      <span
                        key={canon}
                        className="px-2 py-0.5 rounded bg-[#253442] border border-[#354452] font-mono text-[11px] text-[#A8B4C0]"
                      >
                        <strong className="text-[#5B91C9]">{canon}</strong> ← {orig}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </Panel>
      )}

      {demoData && (
        <Panel
          title="Demo Dataset Check (production_disruption_demo_dataset)"
          subtitle={demoData.provenance_disclaimer}
        >
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs mb-3">
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">Files Checked</div>
              <div className="font-mono text-sm font-semibold text-[#22A06B] mt-0.5">
                {demoData.schema_validation.filter((s) => s.schema_valid).length} / {demoData.schema_validation.length} OK
              </div>
            </div>
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">ID Cross-Match</div>
              <div className="font-mono text-sm font-semibold text-[#22A06B] mt-0.5">
                {demoData.crosswalk_validation.all_passed ? 'PASSED (6 assets)' : 'FAILED'}
              </div>
            </div>
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">Unified Data Match</div>
              <div className="font-mono text-sm font-semibold text-[#5B91C9] mt-0.5">
                {demoData.unified_comparison.exact_match ? '100% EXACT' : 'DIFF'}
              </div>
            </div>
            <div className="bg-[#17212B] border border-[#354452] rounded p-2.5">
              <div className="text-[10px] uppercase text-[#A8B4C0]">High-Risk Demo Units</div>
              <div className="font-mono text-sm font-semibold text-[#C65353] mt-0.5">
                {demoData.high_risk_machines.join(', ')}
              </div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#2D3D4B] text-[#A8B4C0] uppercase text-[11px] border-b border-[#354452]">
                <tr>
                  <th className="py-2 px-2.5">Demo Unit</th>
                  <th className="py-2 px-2.5">Line / Model</th>
                  <th className="py-2 px-2.5">Eff % / Downtime</th>
                  <th className="py-2 px-2.5">Max Vib / Temp</th>
                  <th className="py-2 px-2.5">Failures (PdM / AI4I)</th>
                  <th className="py-2 px-2.5">Risk Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#354452]">
                {demoData.machine_insights.map((m) => (
                  <tr key={m.demo_asset_id} className="hover:bg-[#2D3D4B]/50">
                    <td className="py-1.5 px-2.5 font-mono text-[#5B91C9] font-medium">
                      <span className="inline-flex items-center gap-1.5">
                        <FileSpreadsheet className="w-3.5 h-3.5" /> {m.demo_asset_id}
                      </span>
                    </td>
                    <td className="py-1.5 px-2.5 text-[#F1F5F9]">
                      {m.line_id} • {m.model}
                    </td>
                    <td className="py-1.5 px-2.5 font-mono">
                      {m.production_efficiency_pct}% / {m.total_downtime_minutes}m
                    </td>
                    <td className="py-1.5 px-2.5 font-mono">
                      {m.max_vibration} / {m.max_process_temp_k}K
                    </td>
                    <td className="py-1.5 px-2.5 font-mono">
                      {m.pdm_failures} / {m.ai4i_failures}
                    </td>
                    <td className="py-1.5 px-2.5 flex items-center gap-2">
                      <span className="font-mono">{m.operational_risk_score}</span>
                      <StatusBadge value={m.risk_level} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  );
}
