import React, { useState, useEffect } from 'react';
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  useParams,
  useNavigate,
  useLocation,
} from 'react-router-dom';
import { useAuth } from './AuthContext';
import AuthPage from './pages/AuthPage';
import DashboardPage from './pages/DashboardPage';
import WorkspacePage from './pages/WorkspacePage';
import ErrorBoundary from './components/ErrorBoundary';
import { getWorkspace } from './api/client';
import { Loader2, AlertTriangle } from 'lucide-react';

function WorkspaceRoute() {
  const { workspaceId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();

  const [workspace, setWorkspace] = useState(
    location.state?.workspace?.id === workspaceId ? location.state.workspace : null
  );
  const [loading, setLoading] = useState(!workspace);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!workspace || workspace.id !== workspaceId) {
      setLoading(true);
      getWorkspace(workspaceId)
        .then((data) => {
          setWorkspace(data);
          setError(null);
        })
        .catch((err) => {
          console.error('Failed to load workspace:', err);
          setError(err.response?.data?.detail || 'Workspace not found');
        })
        .finally(() => {
          setLoading(false);
        });
    }
  }, [workspaceId]);

  if (loading) {
    return (
      <div className="min-h-screen bg-[#080D1A] flex flex-col items-center justify-center text-slate-300 space-y-3 ambient-glow">
        <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
        <p className="text-xs uppercase tracking-wider font-semibold font-mono text-cyan-300">
          Loading Workspace...
        </p>
      </div>
    );
  }

  if (error || !workspace) {
    return (
      <div className="min-h-screen bg-[#080D1A] flex flex-col items-center justify-center text-slate-200 p-6 space-y-4 ambient-glow">
        <div className="w-12 h-12 rounded-2xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400 shadow-lg shadow-rose-500/10">
          <AlertTriangle className="w-6 h-6" />
        </div>
        <h2 className="text-lg font-bold text-white">Workspace Not Found</h2>
        <p className="text-sm text-slate-300 max-w-md text-center">
          {error || 'The requested workspace could not be located.'}
        </p>
        <button
          onClick={() => navigate('/')}
          className="px-5 py-2.5 bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-blue-500 text-white rounded-xl text-xs font-bold shadow-md shadow-cyan-500/20 transition cursor-pointer"
        >
          Return to Dashboard
        </button>
      </div>
    );
  }

  return (
    <WorkspacePage
      workspace={workspace}
      onBackToDashboard={() => navigate('/')}
    />
  );
}

function DashboardRoute() {
  const navigate = useNavigate();

  return (
    <DashboardPage
      onSelectWorkspace={(ws) => {
        navigate(`/workspaces/${ws.id}`, { state: { workspace: ws } });
      }}
    />
  );
}

function AppRoutes() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-[#080D1A] flex flex-col items-center justify-center text-slate-300 space-y-3 ambient-glow">
        <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
        <p className="text-xs uppercase tracking-wider font-semibold font-mono text-cyan-300">
          Initializing ResearchMate AI...
        </p>
      </div>
    );
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<AuthPage />} />
        <Route path="/register" element={<AuthPage />} />
        <Route path="*" element={<AuthPage />} />
      </Routes>
    );
  }

  return (
    <Routes>
      <Route path="/" element={<DashboardRoute />} />
      <Route path="/dashboard" element={<DashboardRoute />} />
      <Route path="/workspaces/:workspaceId" element={<WorkspaceRoute />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </ErrorBoundary>
  );
}
