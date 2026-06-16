import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { useAuthStore } from './store';
import Layout from './components/Layout/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import WorkflowPage from './pages/WorkflowPage';
import ExecutionPage from './pages/ExecutionPage';
import CustomersPage from './pages/CustomersPage';
import ReportsPage from './pages/ReportsPage';
import AICommandPage from './pages/AICommandPage';
import DataExplorerPage from './pages/DataExplorerPage';
import ErrorBoundary from './components/ErrorBoundary';

function PrivateRoute({ children }) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return isAuthenticated ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <PrivateRoute>
              <ErrorBoundary>
                <Layout />
              </ErrorBoundary>
            </PrivateRoute>
          }
        >
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="workflow" element={<WorkflowPage />} />
          <Route path="execution/:id" element={<ExecutionPage />} />
          <Route path="executions/:id" element={<Navigate to="/dashboard" replace />} />
          <Route path="customers" element={<CustomersPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="ai" element={<AICommandPage />} />
          <Route path="data-explorer" element={<DataExplorerPage />} />
          {/* Catch-all: any unknown sub-path redirects to dashboard */}
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Route>
        {/* Top-level catch-all for completely unknown paths */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
