import React, { useState, useEffect } from 'react';
import { 
  ArrowLeft, 
  Layers, 
  Terminal, 
  Bot, 
  Database, 
  Binary, 
  Scissors, 
  AlertTriangle, 
  Key, 
  Package, 
  FileCode2, 
  Network 
} from 'lucide-react';
import { fetchProject, fetchProjectAnalysis } from '../services/api';
import Badge from '../components/ui/Badge';
import Button from '../components/ui/Button';
import LoadingSpinner from '../components/ui/LoadingSpinner';
import ArchitectureDiagram from '../components/ArchitectureDiagram';
import styles from './AnalysisPage.module.css';

export default function AnalysisPage({ projectId, onNavigate }) {
  const [project, setProject] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!projectId) {
      onNavigate('projects');
      return;
    }

    const loadData = async () => {
      try {
        setLoading(true);
        setError(null);
        const [projData, analysisData] = await Promise.all([
          fetchProject(projectId),
          fetchProjectAnalysis(projectId)
        ]);
        setProject(projData);
        setAnalysis(analysisData);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    loadData();
  }, [projectId]);

  if (loading) {
    return <LoadingSpinner message="Inspecting project architecture..." />;
  }

  if (error || !project || !analysis) {
    return (
      <div>
        <div className={styles.backRow} onClick={() => onNavigate('projects')}>
          <ArrowLeft size={16} /> Back to Projects
        </div>
        <div style={{
          padding: '24px',
          background: 'rgba(239, 68, 68, 0.1)',
          border: '1px solid rgba(239, 68, 68, 0.3)',
          borderRadius: 'var(--radius-lg)',
          color: 'var(--status-failed-text)',
          marginTop: '16px'
        }}>
          <h3>Failed to load analysis</h3>
          <p style={{ marginTop: '8px' }}>{error || 'No analysis record found for this project.'}</p>
          <Button style={{ marginTop: '16px' }} variant="outline" onClick={() => onNavigate('projects')}>
            Back to Projects
          </Button>
        </div>
      </div>
    );
  }

  const report = analysis.report_json || {};
  const warnings = report.warnings || [];
  const routes = report.routes || [];
  const envVars = report.env_vars || [];
  const dependencies = report.dependencies || [];
  const dependencyFiles = report.dependency_files || [];

  return (
    <div>
      <div className={styles.header}>
        <div className={styles.titleArea}>
          <div className={styles.backRow} onClick={() => onNavigate('projects')}>
            <ArrowLeft size={16} /> Projects
          </div>
          <div className={styles.titleWithBadge}>
            <h1>{project.name}</h1>
            <Badge variant={analysis.compatibility}>
              {analysis.compatibility}
            </Badge>
          </div>
          {project.description && (
            <p style={{ color: 'var(--text-secondary)', fontSize: '13px' }}>
              {project.description}
            </p>
          )}
        </div>
      </div>

      {/* Warnings & Diagnostics Banner */}
      {warnings.length > 0 && (
        <div className={styles.warningsBox}>
          <div style={{ fontWeight: 600, fontSize: '14px', color: 'var(--status-needs-config-text)', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <AlertTriangle size={18} /> Architecture Inspection Notices ({warnings.length})
          </div>
          {warnings.map((warn, i) => (
            <div key={i} className={styles.warningItem}>
              <span>•</span>
              <span>{warn}</span>
            </div>
          ))}
        </div>
      )}

      {/* Flow Diagram */}
      <ArchitectureDiagram analysis={analysis} />

      {/* Architecture Component Cards Grid */}
      <div className={styles.grid}>
        <div className={styles.cardItem}>
          <div className={styles.cardItemTitle}>
            <Terminal size={14} /> Framework & Language
          </div>
          <div className={styles.cardItemValue}>
            {analysis.framework !== 'unknown' ? analysis.framework : 'not detected'}
          </div>
          <div className={styles.cardItemSub}>
            Language: <span style={{ fontFamily: 'var(--font-mono)' }}>{analysis.language}</span>
          </div>
        </div>

        <div className={styles.cardItem}>
          <div className={styles.cardItemTitle}>
            <FileCode2 size={14} /> Entry Point
          </div>
          <div className={styles.cardItemValue}>
            {analysis.entry_point || 'not detected'}
          </div>
          <div className={styles.cardItemSub}>
            Primary execution script or handler
          </div>
        </div>

        <div className={styles.cardItem}>
          <div className={styles.cardItemTitle}>
            <Bot size={14} /> LLM Provider
          </div>
          <div className={styles.cardItemValue}>
            {analysis.llm_provider || 'not detected'}
          </div>
          <div className={styles.cardItemSub}>
            Model generation provider
          </div>
        </div>

        <div className={styles.cardItem}>
          <div className={styles.cardItemTitle}>
            <Database size={14} /> Vector Store
          </div>
          <div className={styles.cardItemValue}>
            {analysis.vector_db || 'not detected'}
          </div>
          <div className={styles.cardItemSub}>
            Vector index or document storage
          </div>
        </div>

        <div className={styles.cardItem}>
          <div className={styles.cardItemTitle}>
            <Binary size={14} /> Embedding Model
          </div>
          <div className={styles.cardItemValue}>
            {analysis.embedding_model || 'not detected'}
          </div>
          <div className={styles.cardItemSub}>
            Vector representation model
          </div>
        </div>

        <div className={styles.cardItem}>
          <div className={styles.cardItemTitle}>
            <Scissors size={14} /> Chunking & Splitting
          </div>
          <div className={styles.cardItemValue}>
            {analysis.chunking_strategy || 'not detected'}
          </div>
          <div className={styles.cardItemSub}>
            Text segmenter / chunking parameters
          </div>
        </div>
      </div>

      {/* Detected API Routes */}
      <div className={styles.section}>
        <div className={styles.sectionTitle}>
          <Network size={18} /> Detected API Endpoints ({routes.length})
        </div>
        {routes.length > 0 ? (
          <table className={styles.routesTable}>
            <thead>
              <tr>
                <th>Method</th>
                <th>Route Path</th>
                <th>Handler Function</th>
                <th>Source File</th>
              </tr>
            </thead>
            <tbody>
              {routes.map((rt, i) => (
                <tr key={i}>
                  <td>
                    <span className={styles.methodBadge}>{rt.method}</span>
                  </td>
                  <td style={{ color: 'var(--text-accent)' }}>{rt.path}</td>
                  <td>{rt.handler}()</td>
                  <td style={{ color: 'var(--text-muted)' }}>{rt.file}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div style={{
            padding: '16px',
            background: 'var(--bg-card)',
            border: 'var(--border-hairline)',
            borderRadius: 'var(--radius-md)',
            color: 'var(--text-muted)',
            fontStyle: 'italic',
            fontSize: '13px'
          }}>
            No declared HTTP API endpoints found. If this is a Streamlit/Gradio app or a Python script/package, evaluation adapter will connect via script/function call.
          </div>
        )}
      </div>

      {/* Required Environment Variables */}
      <div className={styles.section}>
        <div className={styles.sectionTitle}>
          <Key size={18} /> Required Environment Variables ({envVars.length})
        </div>
        {envVars.length > 0 ? (
          <div className={styles.tagsCloud}>
            {envVars.map((env, i) => (
              <span key={i} className={styles.tag}>
                {env}
              </span>
            ))}
          </div>
        ) : (
          <div style={{ color: 'var(--text-muted)', fontStyle: 'italic', fontSize: '13px' }}>
            No environment variables referenced.
          </div>
        )}
      </div>

      {/* Dependencies & Manifest Files */}
      <div className={styles.section} style={{ marginBottom: '40px' }}>
        <div className={styles.sectionTitle}>
          <Package size={18} /> Dependencies & Manifests
        </div>
        <div style={{ marginBottom: '10px', fontSize: '12px', color: 'var(--text-muted)' }}>
          Manifest files:{' '}
          {dependencyFiles.length > 0
            ? dependencyFiles.join(', ')
            : 'None found'}
        </div>
        {dependencies.length > 0 ? (
          <div className={styles.tagsCloud}>
            {dependencies.map((pkg, i) => (
              <span key={i} className={styles.tag} style={{ color: 'var(--text-primary)' }}>
                {pkg}
              </span>
            ))}
          </div>
        ) : (
          <div style={{ color: 'var(--text-muted)', fontStyle: 'italic', fontSize: '13px' }}>
            No dependencies manifest found in this archive.
          </div>
        )}
      </div>
    </div>
  );
}
