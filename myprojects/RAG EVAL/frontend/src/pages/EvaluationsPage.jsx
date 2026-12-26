import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  FlaskConical, Play, RefreshCw, AlertCircle, ChevronRight, ChevronDown,
  CheckCircle, XCircle, Clock, Info, BarChart2, ArrowLeft,
  Copy, Check, Search, Filter, ShieldAlert, Sparkles, RotateCcw
} from 'lucide-react';
import {
  fetchProjects, fetchDatasets, fetchDatasetVersions,
  fetchProjectAnalysis
} from '../services/api';
import styles from './EvaluationsPage.module.css';

const RAGAS_METRICS = [
  { id: 'faithfulness', label: 'Faithfulness' },
  { id: 'answer_relevancy', label: 'Answer Relevancy' },
  { id: 'context_precision', label: 'Context Precision' },
  { id: 'context_recall', label: 'Context Recall' },
  { id: 'answer_correctness', label: 'Answer Correctness' },
];

const DEEPEVAL_METRICS = [
  { id: 'faithfulness', label: 'Faithfulness' },
  { id: 'answer_relevancy', label: 'Answer Relevancy' },
  { id: 'hallucination', label: 'Hallucination' },
  { id: 'answer_correctness', label: 'Answer Correctness' },
];

const API_BASE = '/api';

async function _post(url, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
}

async function _get(url) {
  const res = await fetch(url);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
}

function StateBadge({ state }) {
  const stateNormalized = (state || '').toLowerCase();
  let cls = styles.statePending;
  let label = state;

  if (['queued', 'pending'].includes(stateNormalized)) {
    cls = styles.stateQueued;
    label = 'Queued';
  } else if (stateNormalized === 'running') {
    cls = styles.stateRunning;
    label = 'Running';
  } else if (stateNormalized === 'completed') {
    cls = styles.stateCompleted;
    label = 'Completed';
  } else if (['completed_with_errors', 'partial'].includes(stateNormalized)) {
    cls = styles.stateCompletedWithErrors;
    label = 'Completed (Errors)';
  } else if (stateNormalized === 'failed') {
    cls = styles.stateFailed;
    label = 'Failed';
  }

  const isProgressing = ['queued', 'pending', 'running'].includes(stateNormalized);

  return (
    <span className={`${styles.stateBadge} ${cls}`}>
      {isProgressing && <span className={styles.pulseDot} />}
      {label}
    </span>
  );
}

function ScorePill({ score }) {
  if (score == null) {
    return <span className={`${styles.scorePill} ${styles.scoreNone}`}>N/A</span>;
  }
  const pct = (score * 100).toFixed(1);
  let cls = styles.scoreHigh;
  if (score < 0.4) cls = styles.scoreLow;
  else if (score < 0.7) cls = styles.scoreMid;

  return <span className={`${styles.scorePill} ${cls}`}>{pct}%</span>;
}

function QuestionStatusBadge({ status }) {
  const s = (status || '').toLowerCase();
  if (s === 'passed') {
    return <span className={`${styles.qStatusBadge} ${styles.qStatusPassed}`}>✓ Passed</span>;
  }
  if (s === 'warning') {
    return <span className={`${styles.qStatusBadge} ${styles.qStatusWarning}`}>⚠ Warning</span>;
  }
  if (s === 'failed') {
    return <span className={`${styles.qStatusBadge} ${styles.qStatusFailed}`}>✕ Failed</span>;
  }
  return <span className={`${styles.qStatusBadge} ${styles.qStatusUnavailable}`}>Unavailable</span>;
}

function QuestionResultAccordion({ cr, index }) {
  const [expanded, setExpanded] = useState(false);
  const [copiedAnswer, setCopiedAnswer] = useState(false);

  const handleCopy = (text) => {
    navigator.clipboard.writeText(text);
    setCopiedAnswer(true);
    setTimeout(() => setCopiedAnswer(false), 2000);
  };

  return (
    <div className={styles.caseCard}>
      <div className={styles.caseCardSummary} onClick={() => setExpanded(!expanded)}>
        <div className={styles.caseCardLeft}>
          <span className={styles.caseNumber}>#{index + 1}</span>
          <QuestionStatusBadge status={cr.status} />
          <span className={styles.caseQuestionText}>{cr.question}</span>
          {cr.category && <span className={styles.caseCategoryBadge}>{cr.category}</span>}
        </div>
        <div className={styles.caseCardRight}>
          {cr.rag_latency_ms != null && (
            <span className={styles.latencyBadge}>{cr.rag_latency_ms}ms</span>
          )}
          <ScorePill score={cr.overall_score} />
          {expanded ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
        </div>
      </div>

      {expanded && (
        <div className={styles.caseCardBody}>
          {cr.rag_error && (
            <div className={styles.errorBanner}>
              <AlertCircle size={15} />
              <div>
                <strong>RAG Invocation Error:</strong> {cr.rag_error}
              </div>
            </div>
          )}

          {/* Side-by-side Answer Comparison */}
          <div className={styles.answersComparison}>
            <div className={styles.answerBlock}>
              <div className={styles.answerBlockHeader}>
                <span className={styles.answerBlockTitle}>Generated Answer (RAG Output)</span>
                {cr.generated_answer && (
                  <button
                    className={`${styles.btn} ${styles.btnSecondary}`}
                    style={{ padding: '0.2rem 0.5rem', fontSize: '0.75rem' }}
                    onClick={(e) => { e.stopPropagation(); handleCopy(cr.generated_answer); }}
                  >
                    {copiedAnswer ? <Check size={12} /> : <Copy size={12} />}
                    {copiedAnswer ? 'Copied' : 'Copy'}
                  </button>
                )}
              </div>
              <div className={styles.answerContent}>
                {cr.generated_answer || <em style={{ color: 'var(--text-muted)' }}>No answer produced.</em>}
              </div>
            </div>

            <div className={styles.answerBlock}>
              <div className={styles.answerBlockHeader}>
                <span className={styles.answerBlockTitle}>Reference Ground Truth</span>
              </div>
              <div className={styles.answerContent}>
                {cr.reference_answer || <em style={{ color: 'var(--text-muted)' }}>No reference answer provided for this test case.</em>}
              </div>
            </div>
          </div>

          {/* Retrieved Contexts Viewer */}
          <div className={styles.contextsViewer}>
            <div className={styles.answerBlockHeader}>
              <span className={styles.answerBlockTitle}>
                Retrieved Contexts ({cr.retrieved_contexts?.length || 0} chunks)
              </span>
            </div>
            {cr.retrieved_contexts?.length > 0 ? (
              <div className={styles.contextsList}>
                {cr.retrieved_contexts.map((ctx, i) => (
                  <div key={i} className={styles.contextChunk}>
                    <span style={{ color: 'var(--accent-primary)', marginRight: '0.5rem', fontWeight: 600 }}>
                      [Chunk {i + 1}]
                    </span>
                    {ctx}
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.83rem', fontStyle: 'italic' }}>
                Zero contexts returned by the RAG.
              </div>
            )}
          </div>

          {/* Detailed Metric Scores Breakdown */}
          <div className={styles.metricDetailsGrid}>
            {/* RAGAS Metrics */}
            <div className={styles.metricDetailBox}>
              <div className={styles.answerBlockTitle} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <BarChart2 size={13} /> RAGAS Metric Scores
              </div>
              {cr.ragas_metrics?.length > 0 ? (
                cr.ragas_metrics.map((m, i) => {
                  const isSuccess = m.status === 'success';
                  return (
                    <div key={i} className={styles.metricScoreLine}>
                      <div className={styles.metricScoreHeader}>
                        <span style={{ textTransform: 'capitalize', color: 'var(--text-secondary)' }}>
                          {m.metric_name.replace(/_/g, ' ')}
                        </span>
                        {isSuccess ? (
                          <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--status-ready-text)' }}>
                            {m.value?.toFixed(3)}
                          </span>
                        ) : (
                          <span style={{ fontSize: '0.78rem', color: m.status === 'failed' ? 'var(--status-failed-text)' : 'var(--text-muted)' }}>
                            {m.status}
                          </span>
                        )}
                      </div>
                      {isSuccess && (
                        <div className={styles.metricScoreBar}>
                          <div className={styles.metricScoreBarFill} style={{ width: `${Math.max(0, Math.min(100, (m.value || 0) * 100))}%` }} />
                        </div>
                      )}
                      {m.reason && <span className={styles.metricReasonText}>{m.reason}</span>}
                    </div>
                  );
                })
              ) : (
                <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>No RAGAS metrics evaluated.</span>
              )}
            </div>

            {/* DeepEval Metrics */}
            <div className={styles.metricDetailBox}>
              <div className={styles.answerBlockTitle} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <FlaskConical size={13} /> DeepEval Metric Scores
              </div>
              {cr.deepeval_metrics?.length > 0 ? (
                cr.deepeval_metrics.map((m, i) => {
                  const isSuccess = m.status === 'success';
                  return (
                    <div key={i} className={styles.metricScoreLine}>
                      <div className={styles.metricScoreHeader}>
                        <span style={{ textTransform: 'capitalize', color: 'var(--text-secondary)' }}>
                          {m.metric_name.replace(/_/g, ' ')}
                        </span>
                        {isSuccess ? (
                          <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--status-ready-text)' }}>
                            {m.value?.toFixed(3)}
                          </span>
                        ) : (
                          <span style={{ fontSize: '0.78rem', color: m.status === 'failed' ? 'var(--status-failed-text)' : 'var(--text-muted)' }}>
                            {m.status}
                          </span>
                        )}
                      </div>
                      {isSuccess && (
                        <div className={styles.metricScoreBar}>
                          <div className={styles.metricScoreBarFill} style={{ width: `${Math.max(0, Math.min(100, (m.value || 0) * 100))}%` }} />
                        </div>
                      )}
                      {m.reason && <span className={styles.metricReasonText}>{m.reason}</span>}
                    </div>
                  );
                })
              ) : (
                <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>No DeepEval metrics evaluated.</span>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function EvaluationsPage({ projectId: propProjectId }) {
  const [view, setView] = useState('list'); // 'list' | 'detail'
  const [selectedRunId, setSelectedRunId] = useState(null);

  // Setup / Dialog state
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [projects, setProjects] = useState([]);
  const [selectedProject, setSelectedProject] = useState(propProjectId || '');
  const [datasets, setDatasets] = useState([]);
  const [selectedDataset, setSelectedDataset] = useState('');
  const [versions, setVersions] = useState([]);
  const [selectedVersion, setSelectedVersion] = useState('');
  const [ragasMetricsSet, setRagasMetricsSet] = useState(new Set(RAGAS_METRICS.map(m => m.id)));
  const [deepEvalMetricsSet, setDeepEvalMetricsSet] = useState(new Set(DEEPEVAL_METRICS.map(m => m.id)));

  // Data
  const [runs, setRuns] = useState([]);
  const [currentRunDetail, setCurrentRunDetail] = useState(null);

  // Filter & Search state for question results
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  const [loading, setLoading] = useState(false);
  const [launching, setLaunching] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [errorBanner, setErrorBanner] = useState('');
  const [infoBanner, setInfoBanner] = useState('');

  const pollRef = useRef(null);

  // Load initial projects and datasets
  useEffect(() => {
    fetchProjects().then(ps => {
      setProjects(ps);
      if (ps.length && !selectedProject) setSelectedProject(ps[0].id);
    }).catch(() => {});

    fetchDatasets().then(ds => {
      setDatasets(ds);
      if (ds.length && !selectedDataset) setSelectedDataset(ds[0].id);
    }).catch(() => {});

    loadRuns();
  }, []);

  // Load dataset versions when dataset selection changes
  useEffect(() => {
    if (!selectedDataset) return;
    fetchDatasetVersions(selectedDataset)
      .then(vs => {
        setVersions(vs);
        if (vs.length) setSelectedVersion(vs[0].id);
        else setSelectedVersion('');
      })
      .catch(() => {});
  }, [selectedDataset]);

  const loadRuns = useCallback(async () => {
    try {
      const data = await _get(`${API_BASE}/eval-runs`);
      setRuns(data);
    } catch (e) {
      console.error(e);
    }
  }, []);

  const loadRunDetail = useCallback(async (runId) => {
    if (!runId) return;
    try {
      const data = await _get(`${API_BASE}/eval-runs/${runId}`);
      setCurrentRunDetail(data);
      setRuns(prev => prev.map(r => r.id === runId ? { ...r, ...data } : r));
    } catch (e) {
      console.error(e);
    }
  }, []);

  // Polling active runs
  useEffect(() => {
    clearInterval(pollRef.current);
    const activeRuns = runs.filter(r => ['queued', 'pending', 'running'].includes((r.state || '').toLowerCase()));
    if (activeRuns.length > 0) {
      pollRef.current = setInterval(async () => {
        await loadRuns();
        if (selectedRunId) {
          await loadRunDetail(selectedRunId);
        }
      }, 2500);
    }
    return () => clearInterval(pollRef.current);
  }, [runs, selectedRunId]);

  async function handleStartNewRun() {
    if (!selectedProject || !selectedVersion) {
      setErrorBanner('Please select a project and a dataset version with test cases.');
      return;
    }
    setLaunching(true);
    setErrorBanner('');
    try {
      const run = await _post(`${API_BASE}/eval-runs`, {
        project_id: selectedProject,
        dataset_version_id: selectedVersion,
        requested_ragas_metrics: [...ragasMetricsSet],
        requested_deepeval_metrics: [...deepEvalMetricsSet],
      });
      setIsModalOpen(false);
      await loadRuns();
      setSelectedRunId(run.id);
      setView('detail');
      await loadRunDetail(run.id);
      setInfoBanner('Evaluation run started. Processing test cases...');
      setTimeout(() => setInfoBanner(''), 4000);
    } catch (e) {
      setErrorBanner(e.message);
    } finally {
      setLaunching(false);
    }
  }

  async function handleRetryRun(runId) {
    if (!runId) return;
    setRetrying(true);
    setErrorBanner('');
    try {
      await _post(`${API_BASE}/eval-runs/${runId}/retry`, {});
      await loadRuns();
      await loadRunDetail(runId);
      setInfoBanner('Run reset and re-queued for execution.');
      setTimeout(() => setInfoBanner(''), 4000);
    } catch (e) {
      setErrorBanner(e.message);
    } finally {
      setRetrying(false);
    }
  }

  function toggleMetric(set, setFn, id) {
    setFn(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }

  const inspectRun = async (runId) => {
    setSelectedRunId(runId);
    setView('detail');
    await loadRunDetail(runId);
  };

  // Filtered case results for detail view
  const caseResults = currentRunDetail?.case_results || [];
  const filteredCaseResults = caseResults.filter(cr => {
    if (statusFilter !== 'ALL' && (cr.status || '').toUpperCase() !== statusFilter) {
      return false;
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchQuestion = cr.question.toLowerCase().includes(q);
      const matchAnswer = (cr.generated_answer || '').toLowerCase().includes(q);
      const matchRef = (cr.reference_answer || '').toLowerCase().includes(q);
      return matchQuestion || matchAnswer || matchRef;
    }
    return true;
  });

  // Top level stats across runs
  const completedRuns = runs.filter(r => ['completed', 'completed_with_errors', 'partial'].includes((r.state || '').toLowerCase()));
  const scoredRuns = completedRuns.filter(r => r.overall_score != null);
  const avgOverallQuality = scoredRuns.length > 0
    ? (scoredRuns.reduce((acc, r) => acc + r.overall_score, 0) / scoredRuns.length * 100).toFixed(1) + '%'
    : 'N/A';

  return (
    <div className={styles.page}>
      {/* Top Header */}
      {view === 'list' ? (
        <div className={styles.header}>
          <div>
            <h1>Evaluation Runs & Results</h1>
            <p>Execute and analyze comprehensive RAG evaluations with RAGAS and DeepEval judges.</p>
          </div>
          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
            <button className={`${styles.btn} ${styles.btnSecondary}`} onClick={loadRuns}>
              <RefreshCw size={14} /> Refresh
            </button>
            <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={() => setIsModalOpen(true)}>
              <Play size={14} /> New Evaluation Run
            </button>
          </div>
        </div>
      ) : (
        <div>
          <button className={styles.breadcrumb} onClick={() => { setView('list'); setSelectedRunId(null); }}>
            <ArrowLeft size={14} /> Back to all evaluations
          </button>
        </div>
      )}

      {errorBanner && (
        <div className={styles.errorBanner}>
          <AlertCircle size={16} /> {errorBanner}
        </div>
      )}
      {infoBanner && (
        <div className={styles.infoBanner}>
          <Info size={16} /> {infoBanner}
        </div>
      )}

      {/* ============================================================
          VIEW 1: EVALUATION RUNS LIST
         ============================================================ */}
      {view === 'list' && (
        <>
          {/* Summary Stats Bar */}
          <div className={styles.statsBar}>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>Total Evaluation Runs</span>
              <span className={styles.statValue}>{runs.length}</span>
              <span className={styles.statSubtext}>{completedRuns.length} completed</span>
            </div>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>Average Quality Score</span>
              <span className={styles.statValue}>{avgOverallQuality}</span>
              <span className={styles.statSubtext}>Across completed benchmark runs</span>
            </div>
            <div className={styles.statCard}>
              <span className={styles.statLabel}>Active Subprocesses</span>
              <span className={styles.statValue}>
                {runs.filter(r => ['queued', 'pending', 'running'].includes((r.state || '').toLowerCase())).length}
              </span>
              <span className={styles.statSubtext}>Runs in progress</span>
            </div>
          </div>

          {/* Runs Table Panel */}
          <div className={styles.panel}>
            <div className={styles.panelHeader}>
              <span className={styles.panelTitle}>
                <Clock size={16} /> Evaluation History
              </span>
            </div>

            {runs.length === 0 ? (
              <div className={styles.emptyState}>
                <FlaskConical size={40} style={{ color: 'var(--text-muted)' }} />
                <h3 style={{ margin: 0, color: 'var(--text-primary)' }}>No evaluation runs yet</h3>
                <p>Launch an evaluation run to benchmark an uploaded RAG against a dataset.</p>
                <button
                  className={`${styles.btn} ${styles.btnPrimary}`}
                  style={{ marginTop: '0.5rem' }}
                  onClick={() => setIsModalOpen(true)}
                >
                  <Play size={14} /> Start First Evaluation
                </button>
              </div>
            ) : (
              <div className={styles.runsTableContainer}>
                <table className={styles.runsTable}>
                  <thead>
                    <tr>
                      <th>Project</th>
                      <th>Dataset</th>
                      <th>Questions Progress</th>
                      <th>Overall Score</th>
                      <th>Hallucination Rate</th>
                      <th>Status</th>
                      <th>Date</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.map(run => (
                      <tr key={run.id} onClick={() => inspectRun(run.id)}>
                        <td>
                          <div className={styles.runProject}>{run.project_name || `#${run.project_id.slice(0, 8)}`}</div>
                          <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                            Run #{run.id.slice(0, 8)}
                          </span>
                        </td>
                        <td>
                          <div className={styles.runDataset}>
                            {run.dataset_name || 'Dataset'} {run.dataset_version_number ? `(v${run.dataset_version_number})` : ''}
                          </div>
                        </td>
                        <td>
                          <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 600 }}>
                            {run.completed_cases} / {run.total_cases}
                          </span>
                        </td>
                        <td>
                          <ScorePill score={run.overall_score} />
                        </td>
                        <td>
                          {run.hallucination_rate != null ? (
                            <span style={{ fontFamily: 'var(--font-mono)', color: run.hallucination_rate > 0.2 ? 'var(--status-failed-text)' : 'var(--status-ready-text)' }}>
                              {(run.hallucination_rate * 100).toFixed(1)}%
                            </span>
                          ) : (
                            <span style={{ color: 'var(--text-muted)' }}>N/A</span>
                          )}
                        </td>
                        <td>
                          <StateBadge state={run.state} />
                        </td>
                        <td style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                          {new Date(run.created_at).toLocaleString()}
                        </td>
                        <td>
                          <button
                            className={`${styles.btn} ${styles.btnSecondary}`}
                            style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}
                            onClick={(e) => { e.stopPropagation(); inspectRun(run.id); }}
                          >
                            Inspect <ChevronRight size={13} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {/* ============================================================
          VIEW 2: RUN DETAIL & QUESTION INSPECTION
         ============================================================ */}
      {view === 'detail' && currentRunDetail && (
        <>
          {/* Header & Actions */}
          <div className={styles.panel}>
            <div className={styles.runDetailHeader}>
              <div className={styles.runDetailMeta}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                  <span className={styles.runDetailMetaTitle}>
                    {currentRunDetail.project_name || 'Project'} Evaluation
                  </span>
                  <StateBadge state={currentRunDetail.state} />
                </div>
                <div className={styles.runDetailMetaSubtitle}>
                  Run #{currentRunDetail.id} · Dataset: {currentRunDetail.dataset_name || 'Dataset'} {currentRunDetail.dataset_version_number ? `(v${currentRunDetail.dataset_version_number})` : ''} · Started {new Date(currentRunDetail.created_at).toLocaleString()}
                </div>
              </div>

              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                <button
                  className={`${styles.btn} ${styles.btnSecondary}`}
                  onClick={() => loadRunDetail(currentRunDetail.id)}
                >
                  <RefreshCw size={13} /> Refresh
                </button>
                <button
                  className={`${styles.btn} ${styles.btnRetry}`}
                  onClick={() => handleRetryRun(currentRunDetail.id)}
                  disabled={retrying || ['running', 'queued'].includes((currentRunDetail.state || '').toLowerCase())}
                >
                  <RotateCcw size={13} /> {retrying ? 'Re-running…' : 'Retry Run'}
                </button>
              </div>
            </div>

            {/* Real Progress Indicator (No fake progress) */}
            {['queued', 'pending', 'running'].includes((currentRunDetail.state || '').toLowerCase()) && (
              <div style={{ marginTop: '1rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '0.4rem' }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <span className={styles.spinner} /> Evaluating Test Cases
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 600 }}>
                    {currentRunDetail.completed_cases} / {currentRunDetail.total_cases} completed
                  </span>
                </div>
                <div className={styles.progressBarContainer}>
                  <div
                    className={styles.progressBarFill}
                    style={{
                      width: currentRunDetail.total_cases > 0
                        ? `${(currentRunDetail.completed_cases / currentRunDetail.total_cases) * 100}%`
                        : '0%'
                    }}
                  />
                </div>
              </div>
            )}

            {currentRunDetail.error_message && (
              <div className={styles.errorBanner} style={{ marginTop: '1rem' }}>
                <AlertCircle size={16} /> {currentRunDetail.error_message}
              </div>
            )}

            {/* Executive Metric Summary Cards */}
            <div className={styles.metricCardsGrid}>
              {/* Card 1: Overall Quality Score */}
              <div className={styles.metricCard}>
                <div className={styles.metricCardHeader}>
                  <span className={styles.metricCardTitle}><Sparkles size={14} /> Overall Quality</span>
                  <ScorePill score={currentRunDetail.overall_score} />
                </div>
                <div className={styles.metricCardBigNumber}>
                  {currentRunDetail.overall_score != null
                    ? `${(currentRunDetail.overall_score * 100).toFixed(1)}%`
                    : 'N/A'}
                </div>
                <div className={styles.statSubtext}>
                  Aggregate across all completed test case evaluations
                </div>
              </div>

              {/* Card 2: RAGAS Judges */}
              <div className={styles.metricCard}>
                <div className={styles.metricCardHeader}>
                  <span className={styles.metricCardTitle}><BarChart2 size={14} /> RAGAS Metrics</span>
                </div>
                <div className={styles.metricRowsList}>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Faithfulness</span>
                    <span className={styles.metricRowVal}>
                      {currentRunDetail.avg_faithfulness != null ? currentRunDetail.avg_faithfulness.toFixed(3) : 'N/A'}
                    </span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Answer Relevancy</span>
                    <span className={styles.metricRowVal}>
                      {currentRunDetail.avg_answer_relevancy != null ? currentRunDetail.avg_answer_relevancy.toFixed(3) : 'N/A'}
                    </span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Context Precision</span>
                    <span className={styles.metricRowVal}>
                      {currentRunDetail.avg_context_precision != null ? currentRunDetail.avg_context_precision.toFixed(3) : 'N/A'}
                    </span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Context Recall</span>
                    <span className={styles.metricRowVal}>
                      {currentRunDetail.avg_context_recall != null ? currentRunDetail.avg_context_recall.toFixed(3) : 'N/A'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Card 3: DeepEval Judges */}
              <div className={styles.metricCard}>
                <div className={styles.metricCardHeader}>
                  <span className={styles.metricCardTitle}><FlaskConical size={14} /> DeepEval Metrics</span>
                </div>
                <div className={styles.metricRowsList}>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Faithfulness</span>
                    <span className={styles.metricRowVal}>
                      {currentRunDetail.avg_faithfulness != null ? currentRunDetail.avg_faithfulness.toFixed(3) : 'N/A'}
                    </span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Answer Relevancy</span>
                    <span className={styles.metricRowVal}>
                      {currentRunDetail.avg_answer_relevancy != null ? currentRunDetail.avg_answer_relevancy.toFixed(3) : 'N/A'}
                    </span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Hallucination Rate</span>
                    <span className={styles.metricRowVal} style={{ color: currentRunDetail.hallucination_rate > 0.2 ? 'var(--status-failed-text)' : 'inherit' }}>
                      {currentRunDetail.hallucination_rate != null ? `${(currentRunDetail.hallucination_rate * 100).toFixed(1)}%` : 'N/A'}
                    </span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel}>Avg Latency</span>
                    <span className={styles.metricRowVal}>
                      {currentRunDetail.avg_latency_ms != null ? `${currentRunDetail.avg_latency_ms} ms` : 'N/A'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Card 4: Question Result Tallies */}
              <div className={styles.metricCard}>
                <div className={styles.metricCardHeader}>
                  <span className={styles.metricCardTitle}><ShieldAlert size={14} /> Execution Summary</span>
                </div>
                <div className={styles.metricRowsList}>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel} style={{ color: '#10b981' }}>✓ Passed</span>
                    <span className={styles.metricRowVal}>{currentRunDetail.passed_count || 0}</span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel} style={{ color: '#fbbf24' }}>⚠ Warning</span>
                    <span className={styles.metricRowVal}>{currentRunDetail.warning_count || 0}</span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel} style={{ color: '#ef4444' }}>✕ Failed</span>
                    <span className={styles.metricRowVal}>{currentRunDetail.failed_count || 0}</span>
                  </div>
                  <div className={styles.metricRow}>
                    <span className={styles.metricRowLabel} style={{ color: 'var(--text-muted)' }}>Unavailable</span>
                    <span className={styles.metricRowVal}>{currentRunDetail.unavailable_count || 0}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Question Results Section */}
          <div className={styles.panel}>
            <div className={styles.panelHeader}>
              <span className={styles.panelTitle}>
                <Filter size={16} /> Question Evaluations ({caseResults.length})
              </span>
            </div>

            {/* Filter & Search Toolbar */}
            <div className={styles.filterToolbar}>
              <div className={styles.statusFilterGroup}>
                {['ALL', 'PASSED', 'WARNING', 'FAILED', 'UNAVAILABLE'].map(s => {
                  const count = s === 'ALL'
                    ? caseResults.length
                    : caseResults.filter(c => (c.status || '').toUpperCase() === s).length;
                  return (
                    <button
                      key={s}
                      className={`${styles.statusFilterBtn} ${statusFilter === s ? styles.statusFilterBtnActive : ''}`}
                      onClick={() => setStatusFilter(s)}
                    >
                      {s.charAt(0) + s.slice(1).toLowerCase()} ({count})
                    </button>
                  );
                })}
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Search size={14} style={{ color: 'var(--text-muted)' }} />
                <input
                  type="text"
                  className={styles.searchInput}
                  placeholder="Search questions or answers…"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>
            </div>

            {filteredCaseResults.length === 0 ? (
              <div className={styles.emptyState}>
                <p>No questions matching the selected filter.</p>
              </div>
            ) : (
              <div className={styles.caseCardsList}>
                {filteredCaseResults.map((cr, idx) => (
                  <QuestionResultAccordion key={cr.id} cr={cr} index={idx} />
                ))}
              </div>
            )}
          </div>
        </>
      )}

      {/* ============================================================
          MODAL: NEW EVALUATION RUN
         ============================================================ */}
      {isModalOpen && (
        <div className={styles.modalBackdrop} onClick={() => setIsModalOpen(false)}>
          <div className={styles.modalBox} onClick={(e) => e.stopPropagation()}>
            <div className={styles.panelHeader} style={{ marginBottom: 0 }}>
              <span className={styles.panelTitle}><Play size={16} /> Launch Evaluation Run</span>
              <button
                className={`${styles.btn} ${styles.btnSecondary}`}
                style={{ padding: '0.3rem 0.6rem' }}
                onClick={() => setIsModalOpen(false)}
              >
                ✕
              </button>
            </div>

            <div className={styles.setupGrid}>
              <div className={styles.formGroup}>
                <label className={styles.label}>Select Project</label>
                <select
                  className={styles.select}
                  value={selectedProject}
                  onChange={(e) => setSelectedProject(e.target.value)}
                >
                  <option value="">— Select project —</option>
                  {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>

              <div className={styles.formGroup}>
                <label className={styles.label}>Select Dataset</label>
                <select
                  className={styles.select}
                  value={selectedDataset}
                  onChange={(e) => setSelectedDataset(e.target.value)}
                >
                  <option value="">— Select dataset —</option>
                  {datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>

              <div className={`${styles.formGroup} ${styles.formGroupFull}`}>
                <label className={styles.label}>Dataset Version Snapshot</label>
                <select
                  className={styles.select}
                  value={selectedVersion}
                  onChange={(e) => setSelectedVersion(e.target.value)}
                >
                  <option value="">— Select immutable version —</option>
                  {versions.map(v => (
                    <option key={v.id} value={v.id}>
                      v{v.version_number}{v.name ? ` — ${v.name}` : ''} ({v.test_case_count} test cases)
                    </option>
                  ))}
                </select>
              </div>

              {/* RAGAS Metrics Checkboxes */}
              <div className={styles.formGroup}>
                <label className={styles.label}>RAGAS Metrics</label>
                <div className={styles.metricsGrid}>
                  {RAGAS_METRICS.map(m => (
                    <label
                      key={m.id}
                      className={`${styles.metricCheck} ${ragasMetricsSet.has(m.id) ? styles.metricCheckActive : ''}`}
                    >
                      <input
                        type="checkbox"
                        checked={ragasMetricsSet.has(m.id)}
                        onChange={() => toggleMetric(ragasMetricsSet, setRagasMetricsSet, m.id)}
                      />
                      {m.label}
                    </label>
                  ))}
                </div>
              </div>

              {/* DeepEval Metrics Checkboxes */}
              <div className={styles.formGroup}>
                <label className={styles.label}>DeepEval Metrics</label>
                <div className={styles.metricsGrid}>
                  {DEEPEVAL_METRICS.map(m => (
                    <label
                      key={m.id}
                      className={`${styles.metricCheck} ${deepEvalMetricsSet.has(m.id) ? styles.metricCheckActive : ''}`}
                    >
                      <input
                        type="checkbox"
                        checked={deepEvalMetricsSet.has(m.id)}
                        onChange={() => toggleMetric(deepEvalMetricsSet, setDeepEvalMetricsSet, m.id)}
                      />
                      {m.label}
                    </label>
                  ))}
                </div>
              </div>
            </div>

            <div className={styles.formActions}>
              <button className={`${styles.btn} ${styles.btnSecondary}`} onClick={() => setIsModalOpen(false)}>
                Cancel
              </button>
              <button
                className={`${styles.btn} ${styles.btnPrimary}`}
                onClick={handleStartNewRun}
                disabled={launching || !selectedProject || !selectedVersion}
              >
                {launching ? <><span className={styles.spinner} /> Starting…</> : <><Play size={14} /> Start Evaluation</>}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
