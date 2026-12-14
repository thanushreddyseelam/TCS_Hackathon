import React, { useEffect, useState } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import AppLayout from './components/layout/AppLayout';
import { api } from './services/api';
import Alerts from './pages/Alerts';
import BusinessImpact from './pages/BusinessImpact';
import Dashboard from './pages/Dashboard';
import DataManagement from './pages/DataManagement';
import MachineHealth from './pages/MachineHealth';
import ProductionMonitoring from './pages/ProductionMonitoring';
import Recommendations from './pages/Recommendations';
import RootCauseAnalysis from './pages/RootCauseAnalysis';
import ScenarioSimulator from './pages/ScenarioSimulator';
import Settings from './pages/Settings';

const ROUTE_TITLES = [
  { prefix: '/production', title: 'Production Monitoring' },
  { prefix: '/machines', title: 'Machine Health' },
  { prefix: '/alerts', title: 'Disruption Alerts' },
  { prefix: '/root-cause', title: 'Root Cause Analysis' },
  { prefix: '/business-impact', title: 'Business Impact' },
  { prefix: '/recommendations', title: 'Recommendations' },
  { prefix: '/simulator', title: 'Scenario Simulator' },
  { prefix: '/data-management', title: 'Data Management' },
  { prefix: '/settings', title: 'Settings' },
  { prefix: '/', title: 'Overview' },
];

export default function App() {
  const location = useLocation();
  const [selectedPlant, setSelectedPlant] = useState('ALL');
  const [selectedLine, setSelectedLine] = useState('ALL');
  const [dateRange, setDateRange] = useState('30d');
  const [autoRefreshMs, setAutoRefreshMs] = useState(30000);
  const [refreshTick, setRefreshTick] = useState(0);

  const [filterMeta, setFilterMeta] = useState({ plants: [], lines: [], activeAlerts: 0 });

  const loadHeaderMeta = () => {
    api
      .getDashboardOverview()
      .then((res) => {
        setFilterMeta({
          plants: res?.filters?.plants || [],
          lines: res?.filters?.lines || [],
          activeAlerts: res?.kpis?.active_disruption_alerts || 0,
        });
      })
      .catch(() => {});
  };

  useEffect(() => {
    loadHeaderMeta();
  }, [refreshTick]);

  useEffect(() => {
    if (!autoRefreshMs) return undefined;
    const id = setInterval(() => setRefreshTick((t) => t + 1), autoRefreshMs);
    return () => clearInterval(id);
  }, [autoRefreshMs]);

  const currentMatch = ROUTE_TITLES.find((r) =>
    r.prefix === '/' ? location.pathname === '/' : location.pathname.startsWith(r.prefix)
  );
  const pageTitle = currentMatch ? currentMatch.title : 'Overview';

  const triggerManualRefresh = () => setRefreshTick((t) => t + 1);

  return (
    <AppLayout
      pageTitle={pageTitle}
      plants={filterMeta.plants}
      lines={filterMeta.lines}
      selectedPlant={selectedPlant}
      selectedLine={selectedLine}
      dateRange={dateRange}
      onPlantChange={setSelectedPlant}
      onLineChange={setSelectedLine}
      onDateRangeChange={setDateRange}
      activeAlertCount={filterMeta.activeAlerts}
      onRefresh={triggerManualRefresh}
    >
      <Routes>
        <Route
          path="/"
          element={
            <Dashboard
              selectedPlant={selectedPlant}
              selectedLine={selectedLine}
              refreshTick={refreshTick}
            />
          }
        />
        <Route
          path="/production"
          element={<ProductionMonitoring selectedLine={selectedLine} refreshTick={refreshTick} />}
        />
        <Route path="/machines" element={<MachineHealth refreshTick={refreshTick} />} />
        <Route path="/machines/:machineId" element={<MachineHealth refreshTick={refreshTick} />} />
        <Route
          path="/alerts"
          element={<Alerts refreshTick={refreshTick} onAlertsChanged={triggerManualRefresh} />}
        />
        <Route path="/root-cause" element={<RootCauseAnalysis refreshTick={refreshTick} />} />
        <Route path="/business-impact" element={<BusinessImpact refreshTick={refreshTick} />} />
        <Route path="/recommendations" element={<Recommendations refreshTick={refreshTick} />} />
        <Route path="/simulator" element={<ScenarioSimulator />} />
        <Route path="/data-management" element={<DataManagement refreshTick={refreshTick} />} />
        <Route
          path="/settings"
          element={
            <Settings
              autoRefreshMs={autoRefreshMs}
              onAutoRefreshChange={setAutoRefreshMs}
              selectedPlant={selectedPlant}
              selectedLine={selectedLine}
              onResetFilters={() => {
                setSelectedPlant('ALL');
                setSelectedLine('ALL');
              }}
            />
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}
