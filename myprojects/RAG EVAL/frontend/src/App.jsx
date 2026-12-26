import React, { useState } from 'react';
import LandingExperience from './components/landing/LandingExperience';
import Sidebar from './components/Sidebar';
import ProjectsPage from './pages/ProjectsPage';
import UploadPage from './pages/UploadPage';
import AnalysisPage from './pages/AnalysisPage';
import DatasetsPage from './pages/DatasetsPage';
import AdapterPage from './pages/AdapterPage';
import EvaluationsPage from './pages/EvaluationsPage';
import SettingsPage from './pages/SettingsPage';
import styles from './App.module.css';

export default function App() {
  const [showLanding, setShowLanding] = useState(true);
  const [currentRoute, setCurrentRoute] = useState('projects');
  const [selectedProjectId, setSelectedProjectId] = useState(null);

  const handleNavigate = (route) => setCurrentRoute(route);
  const handleSelectProject = (projectId) => {
    setSelectedProjectId(projectId);
  };

  if (showLanding) {
    return (
      <LandingExperience
        onEnterDashboard={() => setShowLanding(false)}
        onNavigateRoute={(route) => {
          setCurrentRoute(route);
          setShowLanding(false);
        }}
      />
    );
  }

  return (
    <div className={styles.layout}>
      <Sidebar
        currentRoute={currentRoute}
        onNavigate={handleNavigate}
        onOpenLanding={() => setShowLanding(true)}
      />
      <main className={styles.mainContent}>
        {currentRoute === 'projects' && (
          <ProjectsPage onNavigate={handleNavigate} onSelectProject={handleSelectProject} />
        )}
        {currentRoute === 'upload' && (
          <UploadPage onNavigate={handleNavigate} onSelectProject={handleSelectProject} />
        )}
        {currentRoute === 'analysis' && (
          <AnalysisPage projectId={selectedProjectId} onNavigate={handleNavigate} />
        )}
        {currentRoute === 'adapter' && (
          <AdapterPage />
        )}
        {currentRoute === 'datasets' && (
          <DatasetsPage />
        )}
        {currentRoute === 'evaluations' && (
          <EvaluationsPage projectId={selectedProjectId} />
        )}
        {currentRoute === 'settings' && (
          <SettingsPage />
        )}
      </main>
    </div>
  );
}
