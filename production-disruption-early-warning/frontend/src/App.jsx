import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Boxes,
  BrainCircuit,
  Cpu,
  Factory,
  FlaskConical,
  LayoutDashboard,
  Lightbulb,
  RefreshCw,
  Sliders,
  UploadCloud,
} from 'lucide-react';
import { api } from './api/client';
import OverviewPage from './pages/OverviewPage';
import MachinesPage from './pages/MachinesPage';
import AlertsPage from './pages/AlertsPage';
import RootCausePage from './pages/RootCausePage';
import ProductionPage from './pages/ProductionPage';
import MaterialWorkforcePage from './pages/MaterialWorkforcePage';
import RecommendationsPage from './pages/RecommendationsPage';
import SimulationPage from './pages/SimulationPage';
import DemoDatasetPage from './pages/DemoDatasetPage';
import AddDatasetPage from './pages/AddDatasetPage';

const NAV_ITEMS = [
  { id: 'overview', label: 'Executive Overview', icon: LayoutDashboard },
  { id: 'machines', label: 'Machine Intelligence', icon: Cpu },
  { id: 'alerts', label: 'Early Warning Center', icon: AlertTriangle },
  { id: 'root-cause', label: 'Root Cause & XAI', icon: BrainCircuit },
  { id: 'production', label: 'Production Intelligence', icon: Factory },
  { id: 'resources', label: 'Material & Workforce', icon: Boxes },
  { id: 'recommendations', label: 'AI Recommendations', icon: Lightbulb },
  { id: 'simulation', label: 'What-If & Demo Replay', icon: Sliders },
  { id: 'demo-pipeline', label: 'Demo Pipeline Lab', icon: FlaskConical },
  { id: 'add-dataset', label: 'Add Dataset', icon: UploadCloud },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [overview, setOverview] = useState(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [error, setError] = useState(null);

  const loadOverview = () => {
    api
      .getDashboardOverview()
      .then((res) => {
        setOverview(res);
        setLastUpdated(new Date().toLocaleTimeString());
        setError(null);
      })
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    loadOverview();
  }, []);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = setInterval(loadOverview, 15000);
    return () => clearInterval(timer);
  }, [autoRefresh]);

  const activeAlertsCount = overview?.kpis?.active_disruption_alerts ?? 0;

  return (
    <div className="min-h-screen flex bg-slate-950 text-slate-100">
      <aside className="w-64 shrink-0 border-r border-slate-800 bg-slate-900/70 hidden lg:flex flex-col justify-between p-4">
        <div>
          <div className="flex items-center gap-2.5 px-2 pb-5 border-b border-slate-800">
            <div className="w-9 h-9 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center">
              <Activity className="w-5 h-5 text-cyan-400" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-slate-100">AegisMfg AI</h1>
              <p className="text-[11px] text-slate-400">Early Warning Platform</p>
            </div>
          </div>

          <nav className="mt-4 space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-xs font-medium transition-colors ${
                    isActive
                      ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4" />
                    {item.label}
                  </span>
                  {item.id === 'alerts' && activeAlertsCount > 0 && (
                    <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-rose-500/20 text-rose-300 font-semibold">
                      {activeAlertsCount}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-800 pt-3 px-2 text-[11px] text-slate-400 space-y-1.5">
          <div className="flex items-center gap-2 text-emerald-400 font-medium">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            Live Inference Ready
          </div>
          <div className="flex items-center justify-between">
            <span>Auto-refresh (15s)</span>
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="accent-cyan-400"
            />
          </div>
          {lastUpdated && <div>Synced: {lastUpdated}</div>}
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="border-b border-slate-800 bg-slate-900/50 px-5 py-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100">
              {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
            </h2>
            <p className="text-xs text-slate-400">
              AI-Enabled Production Disruption Early Warning & Predictive Maintenance System
            </p>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex lg:hidden overflow-x-auto gap-1">
              {NAV_ITEMS.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`px-2.5 py-1 rounded text-xs whitespace-nowrap ${
                    activeTab === item.id
                      ? 'bg-cyan-500/20 text-cyan-300'
                      : 'bg-slate-800 text-slate-400'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
            <button
              onClick={loadOverview}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700 transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </button>
          </div>
        </header>

        <main className="flex-1 p-5 overflow-y-auto">
          {error && (
            <div className="mb-4 bg-rose-500/15 border border-rose-500/40 text-rose-200 px-4 py-3 rounded-xl text-xs">
              Backend connection error: {error}. Ensure FastAPI is running on port 8000.
            </div>
          )}

          <div key={activeTab} className="animate-fade-slide">
            {activeTab === 'overview' && (
              <OverviewPage overview={overview} onNavigate={setActiveTab} />
            )}
            {activeTab === 'machines' && <MachinesPage />}
            {activeTab === 'alerts' && <AlertsPage onAlertsUpdated={loadOverview} />}
            {activeTab === 'root-cause' && <RootCausePage />}
            {activeTab === 'production' && <ProductionPage />}
            {activeTab === 'resources' && <MaterialWorkforcePage />}
            {activeTab === 'recommendations' && <RecommendationsPage />}
            {activeTab === 'simulation' && <SimulationPage />}
            {activeTab === 'demo-pipeline' && <DemoDatasetPage />}
            {activeTab === 'add-dataset' && <AddDatasetPage />}
          </div>
        </main>
      </div>
    </div>
  );
}
