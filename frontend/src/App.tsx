import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import { AuthProvider, useAuth } from './context/AuthContext';
import { DashboardLayout } from './components/layout/DashboardLayout';
import { LandingPage } from './pages/LandingPage';
import { AuthPage } from './pages/AuthPage';
import { OverviewPage } from './pages/OverviewPage';
import { MyPapersPage } from './pages/MyPapersPage';
import { ResearchAnalysisPage } from './pages/ResearchAnalysisPage';
import { PaperComparisonPage } from './pages/PaperComparisonPage';
import { ResearchGapsPage } from './pages/ResearchGapsPage';
import { LiteratureReviewPage } from './pages/LiteratureReviewPage';
import { AssistantPage } from './pages/AssistantPage';
import { KnowledgeGraphPage } from './pages/KnowledgeGraphPage';
import { SettingsPage } from './pages/SettingsPage';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#FFFFFF] flex items-center justify-center text-sm text-[#817B91]">
        Loading PAPERWISE workspace...
      </div>
    );
  }
  if (!user) return <Navigate to="/auth" replace />;
  return <>{children}</>;
};

export const App: React.FC = () => {
  return (
    <MotionConfig reducedMotion="user">
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/auth" element={<AuthPage />} />
            <Route
              path="/app"
              element={
                <ProtectedRoute>
                  <DashboardLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<Navigate to="/app/overview" replace />} />
              <Route path="overview" element={<OverviewPage />} />
              <Route path="papers" element={<MyPapersPage />} />
              <Route path="analysis" element={<ResearchAnalysisPage />} />
              <Route path="comparison" element={<PaperComparisonPage />} />
              <Route path="gaps" element={<ResearchGapsPage />} />
              <Route path="literature" element={<LiteratureReviewPage />} />
              <Route path="assistant" element={<AssistantPage />} />
              <Route path="knowledge-graph" element={<KnowledgeGraphPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </MotionConfig>
  );
};

export default App;
