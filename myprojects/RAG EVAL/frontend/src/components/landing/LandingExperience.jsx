import React, { useState, useEffect, useRef } from 'react';
import { 
  ScanEye, 
  ArrowRight, 
  Layers, 
  ChevronDown, 
  Activity, 
  ShieldCheck, 
  Sparkles,
  ExternalLink,
  Zap
} from 'lucide-react';
import PipelineCanvas from './PipelineCanvas';
import CentralPipelineVisual from './CentralPipelineVisual';
import QualitySignalsWidget from './QualitySignalsWidget';
import ArchitectureModal from './ArchitectureModal';
import styles from './LandingExperience.module.css';

/**
 * LandingExperience
 * Full-screen, high-performance animated opening & landing experience for RAGLens.
 *
 * Entrance Animation Sequence:
 *  0 - 0.5s: Canvas background fades in.
 *  0.3 - 1.0s: Pipeline network illuminates.
 *  0.7 - 1.4s: Central pipeline nodes appear sequentially.
 *  1.0 - 1.8s: Hero heading fades + slides upward.
 *  1.3 - 2.0s: Description appears.
 *  1.6 - 2.2s: Action buttons appear.
 *  2.0s+: Infinite subtle background simulation continues.
 */
export default function LandingExperience({ onEnterDashboard, onNavigateRoute }) {
  const [isArchitectureOpen, setIsArchitectureOpen] = useState(false);
  const [isExiting, setIsExiting] = useState(false);
  const containerRef = useRef(null);

  // Smooth transition into dashboard
  const handleProceed = (route = 'projects') => {
    setIsExiting(true);
    setTimeout(() => {
      if (onNavigateRoute && route) {
        onNavigateRoute(route);
      }
      if (onEnterDashboard) {
        onEnterDashboard();
      }
    }, 450);
  };

  // Scroll detection to transition to dashboard only when user scrolls past bottom
  useEffect(() => {
    let scrollTriggered = false;

    const handleWheel = (e) => {
      if (scrollTriggered || isExiting) return;
      const el = containerRef.current;
      if (!el) return;

      // Allow natural scrolling through the hero, pipeline, and signals.
      // Only transition when already scrolled near bottom and scrolling further down.
      const isAtBottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 60;
      if (isAtBottom && e.deltaY > 50) {
        scrollTriggered = true;
        handleProceed('projects');
      }
    };

    const handleKeyDown = (e) => {
      if (scrollTriggered || isExiting) return;
      if (e.key === 'Enter') {
        scrollTriggered = true;
        handleProceed('projects');
      }
    };

    window.addEventListener('wheel', handleWheel, { passive: true });
    window.addEventListener('keydown', handleKeyDown);

    return () => {
      window.removeEventListener('wheel', handleWheel);
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isExiting]);

  return (
    <div
      ref={containerRef}
      className={`${styles.landingContainer} ${isExiting ? styles.containerExiting : ''}`}
    >
      {/* Living RAG Pipeline Network Background */}
      <div className={styles.canvasWrapper}>
        <PipelineCanvas className={styles.canvas} />
      </div>

      {/* Subtle Radial Vignette & Grid Depth */}
      <div className={styles.vignetteOverlay} aria-hidden="true" />

      {/* Transparent Glass Navigation Header */}
      <header className={styles.navHeader}>
        <div className={styles.brandGroup}>
          <div className={styles.brandIcon}>
            <ScanEye size={20} />
          </div>
          <div className={styles.brandText}>
            <span className={styles.brandName}>RAGLens</span>
            <span className={styles.brandTag}>OBSERVABILITY & EVALUATION</span>
          </div>
        </div>

        <div className={styles.navCenter}>
          <div className={styles.telemetryPill}>
            <span className={styles.telemetryDot} />
            <span className={styles.telemetryText}>SYSTEM READY • 6 JUDGE METRICS</span>
          </div>
        </div>

        <div className={styles.navActions}>
          <button
            className={styles.navLinkBtn}
            onClick={() => setIsArchitectureOpen(true)}
          >
            <Layers size={14} />
            <span>Architecture</span>
          </button>
          <button
            className={styles.navLaunchBtn}
            onClick={() => handleProceed('projects')}
          >
            <span>Launch Dashboard</span>
            <ArrowRight size={14} />
          </button>
        </div>
      </header>

      {/* Main Hero & Pipeline Content */}
      <main className={styles.heroSection}>
        <div className={styles.heroContent}>
          {/* Small Category Label */}
          <div className={styles.heroBadge}>
            <span className={styles.badgePing} />
            <span className={styles.badgeLabel}>RAG EVALUATION & OBSERVABILITY</span>
          </div>

          {/* Main Headline */}
          <h1 className={styles.heroHeading}>
            Evaluate Your <span className={styles.highlightRAG}>RAG</span>.
            <br />
            Understand <span className={styles.highlightResponse}>Every Response</span>.
          </h1>

          {/* Supporting Technical Description */}
          <p className={styles.heroDescription}>
            RAGLens analyzes, executes, and evaluates RAG pipelines using a unified evaluation
            workflow. Inspect multi-stage retrieval, single-query SUT invariants, and dual-judge
            signals across your codebase.
          </p>

          {/* Action Button Row */}
          <div className={styles.heroActions}>
            <button
              className={styles.primaryBtn}
              onClick={() => handleProceed('projects')}
              id="explore-raglens-btn"
            >
              <span className={styles.btnGlowSweep} />
              <span className={styles.btnText}>Explore RAGLens</span>
              <ArrowRight size={16} className={styles.btnArrow} />
            </button>

            <button
              className={styles.secondaryBtn}
              onClick={() => setIsArchitectureOpen(true)}
              id="view-architecture-btn"
            >
              <Layers size={15} />
              <span>View Architecture</span>
            </button>
          </div>
        </div>

        {/* Central Abstract Pipeline Visual */}
        <section className={styles.pipelineWrapper} aria-label="RAG Pipeline Flow">
          <CentralPipelineVisual onSelectNode={() => setIsArchitectureOpen(true)} />
        </section>

        {/* Floating Evaluation Signals Widget */}
        <section className={styles.signalsWrapper} aria-label="Evaluation Signals">
          <QualitySignalsWidget />
        </section>

        {/* Minimal Scroll / Enter Transition Indicator */}
        <div 
          className={styles.scrollIndicator} 
          onClick={() => handleProceed('projects')}
          role="button"
          tabIndex={0}
        >
          <span className={styles.scrollText}>Scroll or click to enter workspace</span>
          <div className={styles.scrollChevron}>
            <ChevronDown size={14} />
          </div>
        </div>
      </main>

      {/* Architecture Overview Drawer / Modal */}
      <ArchitectureModal
        isOpen={isArchitectureOpen}
        onClose={() => setIsArchitectureOpen(false)}
        onLaunchWorkspace={() => handleProceed('projects')}
      />
    </div>
  );
}
