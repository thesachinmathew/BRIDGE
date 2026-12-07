import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { SystemProvider } from './hooks/useSystemStatus';
import { AppShell } from './layouts/AppShell';
import { DatabaseConnectionsPage } from './pages/DatabaseConnectionsPage';
import { DocumentationPage } from './pages/DocumentationPage';
import { EvaluationPage } from './pages/EvaluationPage';
import { NLPEnginePage } from './pages/NLPEnginePage';
import { OverviewPage } from './pages/OverviewPage';
import { PerformanceAndPlansPage } from './pages/PerformanceAndPlansPage';
import { QueryHistoryPage } from './pages/QueryHistoryPage';
import { QueryStudioPage } from './pages/QueryStudioPage';
import { SavedQueriesPage } from './pages/SavedQueriesPage';
import { SchemaExplorerPage } from './pages/SchemaExplorerPage';
import { SettingsPage } from './pages/SettingsPage';
import { VocabularyPage } from './pages/VocabularyPage';

export function App() {
  return (
    <SystemProvider>
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/studio" element={<QueryStudioPage />} />
            <Route path="/history" element={<QueryHistoryPage />} />
            <Route path="/saved" element={<SavedQueriesPage />} />
            <Route path="/connections" element={<DatabaseConnectionsPage />} />
            <Route path="/schema" element={<SchemaExplorerPage defaultTab="diagram" />} />
            <Route path="/relationships" element={<SchemaExplorerPage defaultTab="tables" />} />
            <Route path="/vocabulary" element={<VocabularyPage defaultTab="browse" />} />
            <Route path="/vocabulary-management" element={<VocabularyPage defaultTab="manage" />} />
            <Route path="/performance" element={<PerformanceAndPlansPage defaultTab="performance" />} />
            <Route path="/plans" element={<PerformanceAndPlansPage defaultTab="plans" />} />
            <Route path="/evaluation" element={<EvaluationPage />} />
            <Route path="/engine" element={<NLPEnginePage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/docs" element={<DocumentationPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AppShell>
      </BrowserRouter>
    </SystemProvider>
  );
}

export default App;
