import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

export const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const detail =
      error?.response?.data?.detail ||
      error?.message ||
      'Unable to reach the production monitoring backend.';
    return Promise.reject(new Error(typeof detail === 'string' ? detail : JSON.stringify(detail)));
  }
);

export const api = {
  getHealth: () => http.get('/health'),
  getDashboardOverview: (params = {}) => http.get('/dashboard/overview', { params }),
  getBusinessImpact: (params = {}) => http.get('/dashboard/business-impact', { params }),
  getMachines: (params = { limit: 100 }) => http.get('/machines', { params }),
  getMachineDetail: (machineId) => http.get(`/machines/${encodeURIComponent(machineId)}`),
  getProductionOverview: (params = {}) => http.get('/production/overview', { params }),
  getPredictions: () => http.get('/predictions'),
  analyzePrediction: (payload) => http.post('/predictions/analyze', payload),
  getModelEvaluation: () => http.get('/models/evaluation'),
  getAlerts: (params = {}) => http.get('/alerts', { params }),
  getAlertDetail: (alertId) => http.get(`/alerts/${alertId}`),
  updateAlertStatus: (alertId, status) => http.patch(`/alerts/${alertId}`, { status }),
  getRecommendations: () => http.get('/recommendations'),
  updateRecommendationStatus: (actionId, status) =>
    http.patch(`/recommendations/${encodeURIComponent(actionId)}`, { status }),
  getInventory: (shortageOnly = false) =>
    http.get('/inventory', { params: { shortage_only: shortageOnly } }),
  getWorkforce: (shortageOnly = false) =>
    http.get('/workforce', { params: { shortage_only: shortageOnly } }),
  runWhatIf: (payload) => http.post('/simulation/what-if', payload),
  getScenarios: () => http.get('/simulation/scenarios'),
  replayScenario: (scenarioId, step) =>
    http.post('/simulation/replay', { scenario_id: scenarioId, step }),
  getDatasetsCatalog: () => http.get('/datasets/catalog'),
  listUploadedDatasets: () => http.get('/datasets'),
  getUploadedDataset: (datasetId) => http.get(`/datasets/${encodeURIComponent(datasetId)}`),
  deleteUploadedDataset: (datasetId) => http.delete(`/datasets/${encodeURIComponent(datasetId)}`),
  uploadDataset: (file, datasetName, isSynthetic = true) => {
    const formData = new FormData();
    formData.append('file', file);
    if (datasetName) formData.append('dataset_name', datasetName);
    formData.append('is_synthetic', String(isSynthetic));
    return http.post('/datasets/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  getSampleTemplateText: () =>
    axios.get(`${API_BASE_URL}/datasets/sample-template`, { responseType: 'text' }).then((r) => r.data),
  getDemoPipelineOverview: () => http.get('/demo/overview'),
  getDemoScenario: (assetId) => http.get(`/demo/scenario/${encodeURIComponent(assetId)}`),
  getAnomalyOverview: (datasetId) =>
    http.get('/anomalies/overview', { params: datasetId ? { dataset_id: datasetId } : {} }),
  getAnomalyMachineHistory: (datasetId, machineId) =>
    http.get(`/anomalies/${encodeURIComponent(datasetId)}/machines/${encodeURIComponent(machineId)}`),
  getAnomalySampleCsvText: (kind = 'abnormal') =>
    axios.get(`${API_BASE_URL}/anomalies/sample-csv`, { params: { kind }, responseType: 'text' }).then((r) => r.data),
  analyzeAnomalyCsv: (file, datasetName, isSynthetic = true) => {
    const formData = new FormData();
    formData.append('file', file);
    if (datasetName) formData.append('dataset_name', datasetName);
    formData.append('is_synthetic', String(isSynthetic));
    return http.post('/anomalies/analyze', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};
