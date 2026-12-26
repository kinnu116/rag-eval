import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Settings, Play, Square, RefreshCw, AlertCircle, CheckCircle, Terminal, Zap, Info } from 'lucide-react';
import {
  fetchProjects,
  fetchAdapter, upsertAdapter, validateAdapter,
  fetchProcessState, startProcess, stopProcess, fetchProcessLogs, checkEntrypoint,
  fetchProjectAnalysis
} from '../services/api';
import styles from './AdapterPage.module.css';

const DEFAULT_ADAPTER = {
  adapter_type: 'http_post',
  endpoint: 'http://127.0.0.1:8001/query',
  http_method: 'POST',
  request_schema: JSON.stringify({ question_key: 'question' }, null, 2),
  response_mapping: JSON.stringify({ answer_path: 'answer', contexts_path: 'contexts' }, null, 2),
  headers: '{}',
  timeout_seconds: 30,
};

function parseJson(str, fallback) {
  try { return JSON.parse(str); } catch { return fallback; }
}

function StateIndicator({ state }) {
  const cls = {
    preparing: styles.statePreparing,
    starting: styles.stateStarting,
    ready: styles.stateReady,
    failed: styles.stateFailed,
    timeout: styles.stateTimeout,
    stopped: styles.stateStopped,
    stopping: styles.stateStopping,
  }[state] || styles.stateStopped;

  const pulse = ['preparing', 'starting'].includes(state);
  return (
    <span className={`${styles.stateBadge} ${cls}`}>
      {pulse && <span className={styles.pulseDot} />}
      {state}
    </span>
  );
}

export default function AdapterPage() {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [form, setForm] = useState(DEFAULT_ADAPTER);
  const [analysis, setAnalysis] = useState(null);

  const [pageError, setPageError] = useState('');
  const [pageInfo, setPageInfo] = useState('');
  const [saving, setSaving] = useState(false);
  const [validating, setValidating] = useState(false);
  const [validation, setValidation] = useState(null);

  // Process state
  const [proc, setProc] = useState(null);
  const [logs, setLogs] = useState('');
  const [entrypoint, setEntrypoint] = useState(null);
  const [launching, setLaunching] = useState(false);
  const [stopping, setStopping] = useState(false);
  const pollRef = useRef(null);

  // Load projects
  useEffect(() => {
    fetchProjects()
      .then(ps => { setProjects(ps); if (ps.length) setProjectId(ps[0].id); })
      .catch(e => setPageError(e.message));
  }, []);

  const loadAdapter = useCallback(async (pid) => {
    if (!pid) return;
    try {
      const a = await fetchAdapter(pid);
      setForm({
        adapter_type: a.adapter_type,
        endpoint: a.endpoint,
        http_method: a.http_method,
        request_schema: JSON.stringify(a.request_schema, null, 2),
        response_mapping: JSON.stringify(a.response_mapping, null, 2),
        headers: JSON.stringify(a.headers, null, 2),
        timeout_seconds: a.timeout_seconds,
      });
    } catch {
      setForm(DEFAULT_ADAPTER);
    }
  }, []);

  const loadProcess = useCallback(async (pid) => {
    if (!pid) return;
    try {
      const p = await fetchProcessState(pid);
      setProc(p);
    } catch {
      setProc(null);
    }
  }, []);

  const loadEntrypoint = useCallback(async (pid) => {
    if (!pid) return;
    try { setEntrypoint(await checkEntrypoint(pid)); }
    catch { setEntrypoint(null); }
  }, []);

  const loadAnalysis = useCallback(async (pid) => {
    if (!pid) return;
    try { setAnalysis(await fetchProjectAnalysis(pid)); }
    catch { setAnalysis(null); }
  }, []);

  useEffect(() => {
    if (!projectId) return;
    setValidation(null);
    setPageError('');
    setPageInfo('');
    loadAdapter(projectId);
    loadProcess(projectId);
    loadEntrypoint(projectId);
    loadAnalysis(projectId);
  }, [projectId]);

  // Poll process state while active
  useEffect(() => {
    clearInterval(pollRef.current);
    if (proc && ['preparing', 'starting'].includes(proc.state)) {
      pollRef.current = setInterval(async () => {
        try {
          const p = await fetchProcessState(projectId);
          setProc(p);
          if (!['preparing', 'starting'].includes(p.state)) {
            clearInterval(pollRef.current);
            if (p.log_path) {
              const l = await fetchProcessLogs(projectId);
              setLogs(l.content);
            }
          }
        } catch { clearInterval(pollRef.current); }
      }, 2500);
    }
    return () => clearInterval(pollRef.current);
  }, [proc?.state, projectId]);

  async function handleValidate() {
    setValidating(true);
    setValidation(null);
    try {
      const result = await validateAdapter(projectId, buildAdapterPayload());
      setValidation(result);
    } catch (e) {
      setPageError(e.message);
    } finally { setValidating(false); }
  }

  async function handleSave() {
    setSaving(true);
    setPageError('');
    try {
      await upsertAdapter(projectId, buildAdapterPayload());
      setPageInfo('Adapter configuration saved.');
      setTimeout(() => setPageInfo(''), 3000);
    } catch (e) {
      setPageError(e.message);
    } finally { setSaving(false); }
  }

  function buildAdapterPayload() {
    return {
      adapter_type: form.adapter_type,
      endpoint: form.endpoint,
      http_method: form.http_method,
      request_schema: parseJson(form.request_schema, { question_key: 'question' }),
      response_mapping: parseJson(form.response_mapping, { answer_path: 'answer', contexts_path: 'contexts' }),
      headers: parseJson(form.headers, {}),
      timeout_seconds: Number(form.timeout_seconds),
    };
  }

  async function handleStart() {
    setLaunching(true);
    setPageError('');
    setLogs('');
    try {
      const p = await startProcess(projectId, { health_path: '/health', timeout_seconds: 120 });
      setProc(p);
    } catch (e) {
      setPageError(e.message);
    } finally { setLaunching(false); }
  }

  async function handleStop() {
    setStopping(true);
    setPageError('');
    try {
      const p = await stopProcess(projectId);
      setProc(p);
    } catch (e) {
      setPageError(e.message);
    } finally { setStopping(false); }
  }

  async function handleRefreshLogs() {
    try {
      const l = await fetchProcessLogs(projectId);
      setLogs(l.content);
    } catch (e) { setPageError(e.message); }
  }

  const isRunning = proc && ['preparing', 'starting', 'ready'].includes(proc.state);
  const canStart = !isRunning && projectId;
  const canStop = isRunning;

  return (
    <div className={styles.page}>
      <div className={styles.header}>
        <h1>Adapter & Process Control</h1>
        <p>Configure how RAGLens queries the uploaded RAG, then launch it as an isolated subprocess.</p>
      </div>

      {/* Project selector */}
      <div className={styles.panel}>
        <div className={styles.panelHeader}>
          <span className={styles.panelTitle}><Settings size={16} /> Project</span>
        </div>
        <div className={styles.selectorRow}>
          <select className={styles.select} value={projectId} onChange={e => setProjectId(e.target.value)}>
            <option value="">— Select project —</option>
            {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
      </div>

      {pageError && <div className={styles.errorBanner}><AlertCircle size={15} /> {pageError}</div>}
      {pageInfo && <div className={styles.infoBanner}><Info size={15} /> {pageInfo}</div>}

      {projectId && (
        <>
          {/* Adapter Config */}
          <div className={styles.panel}>
            <div className={styles.panelHeader}>
              <span className={styles.panelTitle}><Zap size={16} /> Adapter Configuration</span>
            </div>

            {analysis && (analysis.framework === 'streamlit' || (!analysis.report_json?.routes || analysis.report_json.routes.length === 0)) && (
              <div style={{
                margin: '0.5rem 1.5rem 1rem 1.5rem',
                background: 'rgba(245, 158, 11, 0.12)',
                border: '1px solid rgba(245, 158, 11, 0.35)',
                borderRadius: '6px',
                padding: '0.75rem 1rem',
                color: '#fbbf24',
                display: 'flex',
                alignItems: 'center',
                gap: '0.6rem',
                fontSize: '0.85rem',
                lineHeight: '1.4'
              }}>
                <AlertCircle size={16} style={{ flexShrink: 0 }} />
                <span>No HTTP API endpoint detected. This RAG requires a supported local/script adapter configuration.</span>
              </div>
            )}

            <div className={styles.formGrid}>
              <div className={styles.formGroup}>
                <label className={styles.label}>Adapter Type</label>
                <select className={styles.select}
                  value={form.adapter_type}
                  onChange={e => setForm(f => ({ ...f, adapter_type: e.target.value }))}>
                  <option value="http_post">HTTP POST</option>
                  <option value="http_get">HTTP GET</option>
                </select>
              </div>
              <div className={styles.formGroup}>
                <label className={styles.label}>Timeout (seconds)</label>
                <input className={styles.input} type="number" min={1} max={300}
                  value={form.timeout_seconds}
                  onChange={e => setForm(f => ({ ...f, timeout_seconds: e.target.value }))} />
              </div>
              <div className={`${styles.formGroup} ${styles.formGroupFull}`}>
                <label className={styles.label}>RAG Query Endpoint</label>
                <input className={styles.input}
                  placeholder="http://127.0.0.1:8001/query"
                  value={form.endpoint}
                  onChange={e => setForm(f => ({ ...f, endpoint: e.target.value }))} />
                <span className={styles.hint}>Must point to the locally running RAG (127.0.0.1). RAGLens never calls external URLs.</span>
              </div>
              <div className={styles.formGroup}>
                <label className={styles.label}>Request Schema (JSON)</label>
                <textarea className={styles.textarea}
                  value={form.request_schema}
                  onChange={e => setForm(f => ({ ...f, request_schema: e.target.value }))} />
                <span className={styles.hint}>{`{ "question_key": "question" } — maps the field name for the question in the RAG request body.`}</span>
              </div>
              <div className={styles.formGroup}>
                <label className={styles.label}>Response Mapping (JSON)</label>
                <textarea className={styles.textarea}
                  value={form.response_mapping}
                  onChange={e => setForm(f => ({ ...f, response_mapping: e.target.value }))} />
                <span className={styles.hint}>{`{ "answer_path": "answer", "contexts_path": "contexts" } — field names in the RAG JSON response.`}</span>
              </div>
              <div className={`${styles.formGroup} ${styles.formGroupFull}`}>
                <label className={styles.label}>Headers (JSON) — secrets are masked in API responses</label>
                <textarea className={styles.textarea}
                  placeholder='{"Authorization": "Bearer ..."}'
                  value={form.headers}
                  onChange={e => setForm(f => ({ ...f, headers: e.target.value }))} />
              </div>
            </div>

            {/* Validation result */}
            {validation && (
              <div className={`${styles.validationBox} ${validation.is_valid ? styles.validSuccess : styles.validError}`}
                style={{ marginTop: '1rem' }}>
                <strong>{validation.is_valid ? '✓ Configuration valid' : '✗ Configuration invalid'}</strong>
                {validation.errors.map((e, i) => <div key={i} className={styles.validItem}><AlertCircle size={13} /> {e}</div>)}
                {validation.warnings.map((w, i) => (
                  <div key={i} className={`${styles.validItem}`} style={{ color: 'var(--status-needs-config-text)' }}>
                    <Info size={13} /> {w}
                  </div>
                ))}
              </div>
            )}

            <div className={styles.formActions}>
              <button className={`${styles.btn} ${styles.btnSecondary}`} onClick={handleValidate} disabled={validating}>
                {validating ? 'Validating…' : 'Validate Only'}
              </button>
              <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={handleSave} disabled={saving}>
                {saving ? 'Saving…' : <><CheckCircle size={14} /> Save Configuration</>}
              </button>
            </div>
          </div>

          {/* Process Control */}
          <div className={styles.panel}>
            <div className={styles.panelHeader}>
              <span className={styles.panelTitle}><Terminal size={16} /> RAG Subprocess</span>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button className={`${styles.btn} ${styles.btnSuccess}`} onClick={handleStart}
                  disabled={!canStart || launching}>
                  <Play size={14} /> {launching ? 'Launching…' : 'Start RAG'}
                </button>
                <button className={`${styles.btn} ${styles.btnDanger}`} onClick={handleStop}
                  disabled={!canStop || stopping}>
                  <Square size={14} /> {stopping ? 'Stopping…' : 'Stop'}
                </button>
              </div>
            </div>

            {/* Entrypoint detection */}
            {entrypoint && (
              <div className={styles.entrypointBox}>
                <span style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>Detected start command:</span>
                {entrypoint.can_auto_start
                  ? <span className={styles.entrypointCode}>{entrypoint.detected_command}</span>
                  : <span style={{ color: 'var(--status-needs-config-text)', fontSize: '0.82rem' }}>
                    ⚠ {entrypoint.error}
                  </span>}
              </div>
            )}

            {/* State */}
            <div className={styles.stateRow}>
              {proc
                ? <>
                  <StateIndicator state={proc.state} />
                  {proc.port && <span style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>Port: {proc.port}</span>}
                  {proc.pid && <span style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>PID: {proc.pid}</span>}
                </>
                : <span style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Not started</span>}

              {proc?.state === 'ready' && (
                <span style={{ color: 'var(--status-ready-text)', fontSize: '0.82rem' }}>
                  ✓ RAG is ready to accept queries
                </span>
              )}
              {proc?.error_message && (
                <span style={{ color: 'var(--status-failed-text)', fontSize: '0.82rem' }}>
                  {proc.error_message}
                </span>
              )}
            </div>

            {/* Logs */}
            {(proc?.log_path || logs) && (
              <>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                  <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Process Output</span>
                  <button className={`${styles.btn} ${styles.btnSecondary}`} style={{ padding: '0.3rem 0.6rem', fontSize: '0.78rem' }}
                    onClick={handleRefreshLogs}>
                    <RefreshCw size={12} /> Refresh
                  </button>
                </div>
                <div className={styles.logBox}>
                  {logs || 'Waiting for output…'}
                </div>
              </>
            )}

            {!proc && (
              <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: '0.5rem' }}>
                Start the RAG subprocess so RAGLens can send evaluation queries to it. The RAG must be uploaded first.
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
