import React, { useState, useEffect } from 'react';
import { UploadCloud, Layers, Eye, Trash2, AlertCircle } from 'lucide-react';
import { fetchProjects, archiveProject } from '../services/api';
import Button from '../components/ui/Button';
import Badge from '../components/ui/Badge';
import StatusIndicator from '../components/ui/StatusIndicator';
import EmptyState from '../components/ui/EmptyState';
import LoadingSpinner from '../components/ui/LoadingSpinner';
import styles from './ProjectsPage.module.css';

export default function ProjectsPage({ onNavigate, onSelectProject }) {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadProjects = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchProjects();
      setProjects(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProjects();
  }, []);

  const handleArchive = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to archive this project?')) return;
    try {
      await archiveProject(id);
      loadProjects();
    } catch (err) {
      alert(`Failed to archive: ${err.message}`);
    }
  };

  return (
    <div>
      <div className={styles.header}>
        <div className={styles.titleArea}>
          <h1>RAG Projects Under Test</h1>
          <p>Uploaded target RAG systems ready for static architecture analysis and evaluation.</p>
        </div>
        <Button
          icon={UploadCloud}
          variant="primary"
          onClick={() => onNavigate('upload')}
        >
          Upload New RAG
        </Button>
      </div>

      {loading && <LoadingSpinner message="Loading RAG projects..." />}

      {error && (
        <div style={{
          padding: '16px 20px',
          background: 'rgba(239, 68, 68, 0.1)',
          border: '1px solid rgba(239, 68, 68, 0.3)',
          borderRadius: 'var(--radius-md)',
          color: 'var(--status-failed-text)',
          marginBottom: '20px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
          <Button size="sm" variant="outline" onClick={loadProjects}>Retry</Button>
        </div>
      )}

      {!loading && !error && projects.length === 0 && (
        <EmptyState
          icon={Layers}
          title="No RAG projects uploaded yet"
          description="Upload someone else's complete RAG repository ZIP archive to inspect its architecture, framework, models, and endpoints."
          action={
            <Button
              icon={UploadCloud}
              variant="primary"
              onClick={() => onNavigate('upload')}
            >
              Upload Your First RAG
            </Button>
          }
        />
      )}

      {!loading && !error && projects.length > 0 && (
        <div className={styles.tableCard}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th className={styles.th}>Project Name</th>
                <th className={styles.th}>Framework</th>
                <th className={styles.th}>LLM Provider</th>
                <th className={styles.th}>Vector DB</th>
                <th className={styles.th}>Evaluation Status</th>
                <th className={styles.th}>Status</th>
                <th className={styles.th} style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {projects.map((proj) => {
                const analysis = proj.analysis;
                return (
                  <tr
                    key={proj.id}
                    className={styles.tr}
                    onClick={() => {
                      onSelectProject(proj.id);
                      onNavigate('analysis');
                    }}
                  >
                    <td className={styles.td}>
                      <span className={styles.projectName}>{proj.name}</span>
                      {proj.description && (
                        <div className={styles.projectDesc}>{proj.description}</div>
                      )}
                    </td>
                    <td className={styles.td}>
                      {analysis?.framework ? (
                        <Badge variant="accent">{analysis.framework}</Badge>
                      ) : (
                        <span style={{ color: 'var(--text-muted)' }}>—</span>
                      )}
                    </td>
                    <td className={styles.td}>
                      {analysis?.llm_provider ? (
                        <Badge>{analysis.llm_provider}</Badge>
                      ) : (
                        <span style={{ color: 'var(--text-muted)' }}>—</span>
                      )}
                    </td>
                    <td className={styles.td}>
                      {analysis?.vector_db ? (
                        <Badge>{analysis.vector_db}</Badge>
                      ) : (
                        <span style={{ color: 'var(--text-muted)' }}>—</span>
                      )}
                    </td>
                    <td className={styles.td}>
                      <span className={styles.notEvaluated}>Not evaluated</span>
                    </td>
                    <td className={styles.td}>
                      <StatusIndicator status={proj.status} />
                    </td>
                    <td className={styles.td} style={{ textAlign: 'right' }}>
                      <div className={styles.actions} style={{ justifyContent: 'flex-end' }}>
                        <Button
                          size="sm"
                          variant="secondary"
                          icon={Eye}
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelectProject(proj.id);
                            onNavigate('analysis');
                          }}
                        >
                          Analysis
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          icon={Trash2}
                          onClick={(e) => handleArchive(proj.id, e)}
                        />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
