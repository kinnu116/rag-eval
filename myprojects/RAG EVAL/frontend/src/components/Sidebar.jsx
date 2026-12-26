import React from 'react';
import { Layers, UploadCloud, Activity, Settings, ScanEye, BookOpen, Zap, FlaskConical, Sparkles } from 'lucide-react';
import styles from './Sidebar.module.css';

export default function Sidebar({ currentRoute, onNavigate, onOpenLanding }) {
  const navItems = [
    { id: 'landing',     label: 'Overview',          icon: Sparkles, isLanding: true },
    { id: 'projects',    label: 'Projects',          icon: Layers },
    { id: 'upload',      label: 'Upload RAG',         icon: UploadCloud },
    { id: 'adapter',     label: 'Adapter & Process',  icon: Zap },
    { id: 'datasets',    label: 'Test Cases',         icon: BookOpen },
    { id: 'evaluations', label: 'Evaluations',        icon: FlaskConical },
    { id: 'settings',    label: 'Settings',           icon: Settings },
  ];

  return (
    <aside className={styles.sidebar}>
      <div 
        className={styles.brand}
        onClick={onOpenLanding}
        style={{ cursor: 'pointer' }}
        title="Open Landing Experience"
      >
        <div className={styles.logoRow}>
          <div className={styles.logoIcon}>
            <ScanEye size={20} />
          </div>
          <span className={styles.brandTitle}>RAGLens</span>
        </div>
        <span className={styles.brandSubtitle}>RAG System Evaluator</span>
      </div>

      <nav className={styles.nav}>
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentRoute === item.id;
          return (
            <div
              key={item.id}
              className={`${styles.navItem} ${isActive ? styles.navItemActive : ''}`}
              onClick={() => {
                if (item.isLanding && onOpenLanding) {
                  onOpenLanding();
                } else {
                  onNavigate(item.id);
                }
              }}
            >
              <Icon size={18} />
              <span style={{ flex: 1 }}>{item.label}</span>
            </div>
          );
        })}
      </nav>

      <div className={styles.footer}>
        <div className={styles.versionBadge}>v0.5.0 • Phase 5</div>
        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
          RAGAS + DeepEval Engine
        </div>
      </div>
    </aside>
  );
}
