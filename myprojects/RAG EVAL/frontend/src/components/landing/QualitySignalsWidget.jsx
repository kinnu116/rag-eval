import React from 'react';
import { Activity, ShieldCheck, Target, Sparkles, Scale } from 'lucide-react';
import styles from './QualitySignalsWidget.module.css';

/**
 * QualitySignalsWidget
 * Abstract floating telemetry widget demonstrating multi-signal RAG evaluation.
 * Faithfulness (0.92), Relevance (0.89), Context (0.94), Grounding (0.91).
 */
export default function QualitySignalsWidget() {
  const signals = [
    {
      id: 'faithfulness',
      label: 'FAITHFULNESS',
      score: 0.92,
      display: '0.92',
      judge: 'RAGAS / DeepEval',
      color: '#34d399',
    },
    {
      id: 'relevance',
      label: 'RELEVANCE',
      score: 0.89,
      display: '0.89',
      judge: 'Answer Relevancy',
      color: '#60a5fa',
    },
    {
      id: 'context',
      label: 'CONTEXT',
      score: 0.94,
      display: '0.94',
      judge: 'Precision & Recall',
      color: '#818cf8',
    },
    {
      id: 'grounding',
      label: 'GROUNDING',
      score: 0.91,
      display: '0.91',
      judge: 'Hallucination Check',
      color: '#a78bfa',
    },
  ];

  return (
    <div className={styles.widgetCard}>
      <div className={styles.header}>
        <div className={styles.titleRow}>
          <div className={styles.pulseDot} />
          <span className={styles.title}>RAG QUALITY SIGNALS</span>
        </div>
        <span className={styles.statusBadge}>DUAL JUDGE ACTIVE</span>
      </div>

      <div className={styles.signalsGrid}>
        {signals.map((sig) => (
          <div key={sig.id} className={styles.signalItem}>
            <div className={styles.signalTop}>
              <span className={styles.signalLabel}>{sig.label}</span>
              <span className={styles.signalScore} style={{ color: sig.color }}>
                {sig.display}
              </span>
            </div>
            <div className={styles.meterTrack}>
              <div
                className={styles.meterFill}
                style={{
                  width: `${sig.score * 100}%`,
                  backgroundColor: sig.color,
                  boxShadow: `0 0 10px ${sig.color}40`,
                }}
              />
            </div>
            <span className={styles.signalJudge}>{sig.judge}</span>
          </div>
        ))}
      </div>

      <div className={styles.footerNote}>
        <Scale size={12} className={styles.footerIcon} />
        <span>RAGAS 0.4.3 & DeepEval 4.2.8 • Zero Faked Progress</span>
      </div>
    </div>
  );
}
