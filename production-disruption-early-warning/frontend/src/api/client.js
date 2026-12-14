const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json();
}

export const api = {
  getHealth: () => request('/health'),
  getDashboardOverview: () => request('/dashboard/overview'),
  getMachines: (params = '') => request(`/machines${params}`),
  getMachineDetail: (id) => request(`/machines/${encodeURIComponent(id)}`),
  getProductionOverview: () => request('/production/overview'),
  getPredictions: () => request('/predictions'),
  analyzePrediction: (payload) =>
    request('/predictions/analyze', { method: 'POST', body: JSON.stringify(payload) }),
  getAlerts: (params = '') => request(`/alerts${params}`),
  updateAlertStatus: (id, status) =>
    request(`/alerts/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
  getRecommendations: () => request('/recommendations'),
  getInventory: (shortageOnly = false) =>
    request(`/inventory?shortage_only=${shortageOnly}`),
  getWorkforce: (shortageOnly = false) =>
    request(`/workforce?shortage_only=${shortageOnly}`),
  getModelEvaluation: () => request('/models/evaluation'),
  runWhatIf: (payload) =>
    request('/simulation/what-if', { method: 'POST', body: JSON.stringify(payload) }),
  getScenarios: () => request('/simulation/scenarios'),
  replayScenario: (scenario_id, step) =>
    request('/simulation/replay', {
      method: 'POST',
      body: JSON.stringify({ scenario_id, step }),
    }),
  getDemoPipelineOverview: () => request('/demo/overview'),
  getDemoScenario: (assetId) => request(`/demo/scenario/${encodeURIComponent(assetId)}`),
  listUploadedDatasets: () => request('/datasets'),
  getUploadedDataset: (id) => request(`/datasets/${encodeURIComponent(id)}`),
  deleteUploadedDataset: (id) => request(`/datasets/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  uploadDataset: async (file, datasetName, isSynthetic = true) => {
    const form = new FormData();
    form.append('file', file);
    if (datasetName) form.append('dataset_name', datasetName);
    form.append('is_synthetic', String(isSynthetic));
    const res = await fetch(`${API_BASE}/datasets/upload`, {
      method: 'POST',
      body: form,
    });
    if (!res.ok) {
      const text = await res.text();
      throw new Error(`Upload failed (${res.status}): ${text}`);
    }
    return res.json();
  },
};
