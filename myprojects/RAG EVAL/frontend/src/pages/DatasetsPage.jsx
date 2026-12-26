import React, { useState, useEffect, useCallback } from 'react';
import { Plus, Trash2, BookOpen, GitBranch, AlertCircle, Info, ChevronDown } from 'lucide-react';
import {
  fetchDatasets, createDataset,
  fetchDataset, createTestCase, updateTestCase, deleteTestCase,
  createDatasetVersion, fetchDatasetVersions
} from '../services/api';
import styles from './DatasetsPage.module.css';

const VALID_CATEGORIES = ['factual', 'contextual', 'multi-hop', 'negative', 'out-of-domain', 'custom'];

const EMPTY_FORM = { question: '', reference_answer: '', category: 'factual' };

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [dataset, setDataset] = useState(null);
  const [versions, setVersions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  // New dataset creation
  const [showNewDs, setShowNewDs] = useState(false);
  const [newDsName, setNewDsName] = useState('');
  const [newDsDesc, setNewDsDesc] = useState('');
  const [dsCreating, setDsCreating] = useState(false);

  // Add test case form
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  // Snapshot
  const [snapshotting, setSnapshotting] = useState(false);
  const [snapshotName, setSnapshotName] = useState('');

  const loadDatasets = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const ds = await fetchDatasets();
      setDatasets(ds);
      if (ds.length > 0 && !selectedId) {
        setSelectedId(ds[0].id);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  const loadDatasetDetail = useCallback(async (id) => {
    if (!id) return;
    setLoading(true);
    setError('');
    try {
      const [detail, vers] = await Promise.all([
        fetchDataset(id),
        fetchDatasetVersions(id)
      ]);
      setDataset(detail);
      setVersions(vers);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadDatasets(); }, []);
  useEffect(() => { loadDatasetDetail(selectedId); }, [selectedId]);

  async function handleCreateDataset() {
    if (!newDsName.trim()) return;
    setDsCreating(true);
    try {
      const created = await createDataset({ name: newDsName.trim(), description: newDsDesc.trim() || undefined });
      setDatasets(prev => [created, ...prev]);
      setSelectedId(created.id);
      setNewDsName('');
      setNewDsDesc('');
      setShowNewDs(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setDsCreating(false);
    }
  }

  async function handleAddTestCase() {
    if (!form.question.trim()) { setFormError('Question is required.'); return; }
    setSaving(true);
    setFormError('');
    try {
      await createTestCase(selectedId, {
        question: form.question.trim(),
        reference_answer: form.reference_answer.trim() || undefined,
        category: form.category
      });
      setForm(EMPTY_FORM);
      setShowForm(false);
      await loadDatasetDetail(selectedId);
      setInfo('Test case added.');
      setTimeout(() => setInfo(''), 3000);
    } catch (e) {
      setFormError(e.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(tcId) {
    if (!window.confirm('Delete this test case?')) return;
    try {
      await deleteTestCase(tcId);
      setDataset(prev => ({ ...prev, test_cases: prev.test_cases.filter(tc => tc.id !== tcId) }));
    } catch (e) {
      setError(e.message);
    }
  }

  async function handleToggleActive(tc) {
    try {
      const updated = await updateTestCase(tc.id, { is_active: !tc.is_active });
      setDataset(prev => ({
        ...prev,
        test_cases: prev.test_cases.map(t => t.id === tc.id ? updated : t)
      }));
    } catch (e) {
      setError(e.message);
    }
  }

  async function handleSnapshot() {
    setSnapshotting(true);
    setError('');
    try {
      const ver = await createDatasetVersion(selectedId, { name: snapshotName.trim() || undefined });
      setVersions(prev => [ver, ...prev]);
      setSnapshotName('');
      setInfo(`Snapshot v${ver.version_number} created with ${ver.test_case_count} test cases.`);
      setTimeout(() => setInfo(''), 4000);
    } catch (e) {
      setError(e.message);
    } finally {
      setSnapshotting(false);
    }
  }

  const testCases = dataset?.test_cases || [];

  return (
    <div className={styles.page}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.headerLeft}>
          <h1>Evaluation Datasets</h1>
          <p>Create test case banks and snapshot immutable versions for reproducible evaluation runs.</p>
        </div>
        <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={() => setShowNewDs(v => !v)}>
          <Plus size={15} /> New Dataset
        </button>
      </div>

      {/* New Dataset Form */}
      {showNewDs && (
        <div className={styles.addForm}>
          <div className={styles.formRow}>
            <div className={styles.formGroup}>
              <label className={styles.formLabel}>Dataset Name *</label>
              <input className={styles.input} placeholder="e.g. Healthcare Q&A v1" value={newDsName}
                onChange={e => setNewDsName(e.target.value)} />
            </div>
            <div className={styles.formGroup}>
              <label className={styles.formLabel}>Description</label>
              <input className={styles.input} placeholder="Optional description" value={newDsDesc}
                onChange={e => setNewDsDesc(e.target.value)} />
            </div>
          </div>
          <div className={styles.formActions}>
            <button className={`${styles.btn} ${styles.btnSecondary}`} onClick={() => setShowNewDs(false)}>Cancel</button>
            <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={handleCreateDataset} disabled={dsCreating}>
              {dsCreating ? 'Creating…' : 'Create Dataset'}
            </button>
          </div>
        </div>
      )}

      {/* Status banners */}
      {error && (
        <div className={styles.errorBanner}>
          <AlertCircle size={15} /> {error}
        </div>
      )}
      {info && (
        <div className={styles.infoBanner}>
          <Info size={15} /> {info}
        </div>
      )}

      {datasets.length === 0 && !loading ? (
        <div className={styles.panel}>
          <div className={styles.emptyState}>
            <BookOpen size={32} />
            <p>No datasets yet. Create your first dataset above to start adding test questions.</p>
          </div>
        </div>
      ) : (
        <>
          {/* Dataset Selector */}
          <div className={styles.panel}>
            <div className={styles.panelHeader}>
              <span className={styles.panelTitle}><BookOpen size={16} /> Active Dataset</span>
            </div>
            <div className={styles.selectorRow}>
              <select
                className={styles.select}
                value={selectedId}
                onChange={e => setSelectedId(e.target.value)}
              >
                {datasets.map(ds => (
                  <option key={ds.id} value={ds.id}>
                    {ds.name} ({ds.active_count} active)
                  </option>
                ))}
              </select>
              {dataset && (
                <span style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  {dataset.test_case_count} total · {dataset.active_count} active
                </span>
              )}
            </div>
          </div>

          {/* Test Cases Panel */}
          <div className={styles.panel}>
            <div className={styles.panelHeader}>
              <span className={styles.panelTitle}>
                Test Cases
                {testCases.length > 0 && <span className={styles.badge}>{testCases.length}</span>}
              </span>
              <button className={`${styles.btn} ${styles.btnPrimary}`}
                onClick={() => { setShowForm(v => !v); setFormError(''); }}>
                <Plus size={14} /> Add Question
              </button>
            </div>

            {/* Add Form */}
            {showForm && (
              <div className={styles.addForm}>
                {formError && (
                  <div className={styles.errorBanner} style={{ marginBottom: 0 }}>
                    <AlertCircle size={14} /> {formError}
                  </div>
                )}
                <div className={styles.formGroup} style={{ flex: '1 1 100%' }}>
                  <label className={styles.formLabel}>Question *</label>
                  <textarea className={styles.textarea} rows={2}
                    placeholder="e.g. What are the main causes of type 2 diabetes?"
                    value={form.question}
                    onChange={e => setForm(f => ({ ...f, question: e.target.value }))} />
                </div>
                <div className={styles.formGroup} style={{ flex: '1 1 100%' }}>
                  <label className={styles.formLabel}>Reference Answer <span style={{ color: 'var(--text-muted)' }}>(optional – enables Answer Correctness / Context Recall)</span></label>
                  <textarea className={styles.textarea} rows={2}
                    placeholder="Ground-truth answer for metric calculation…"
                    value={form.reference_answer}
                    onChange={e => setForm(f => ({ ...f, reference_answer: e.target.value }))} />
                </div>
                <div className={styles.formRow}>
                  <div className={styles.formGroup} style={{ flex: '0 0 220px' }}>
                    <label className={styles.formLabel}>Category</label>
                    <select className={styles.select} value={form.category}
                      onChange={e => setForm(f => ({ ...f, category: e.target.value }))}>
                      {VALID_CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
                    </select>
                  </div>
                  <div className={styles.formActions} style={{ flex: 1, alignItems: 'flex-end' }}>
                    <button className={`${styles.btn} ${styles.btnSecondary}`} onClick={() => setShowForm(false)}>Cancel</button>
                    <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={handleAddTestCase} disabled={saving}>
                      {saving ? 'Saving…' : 'Add Test Case'}
                    </button>
                  </div>
                </div>
              </div>
            )}

            {loading ? (
              <div className={styles.emptyState}>
                <div className={styles.spinner} style={{ margin: '0 auto' }} />
                <p>Loading…</p>
              </div>
            ) : testCases.length === 0 ? (
              <div className={styles.emptyState}>
                <Plus size={28} />
                <p>No test cases yet. Click "Add Question" to start building your evaluation set.</p>
              </div>
            ) : (
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Question</th>
                    <th>Reference Answer</th>
                    <th>Category</th>
                    <th>Active</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {testCases.map((tc, idx) => (
                    <tr key={tc.id}>
                      <td style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>{idx + 1}</td>
                      <td><div className={styles.questionText}>{tc.question}</div></td>
                      <td>
                        {tc.reference_answer
                          ? <div className={styles.refText}>{tc.reference_answer.slice(0, 120)}{tc.reference_answer.length > 120 ? '…' : ''}</div>
                          : <span style={{ color: 'var(--text-muted)', fontStyle: 'italic', fontSize: '0.78rem' }}>None</span>}
                      </td>
                      <td><span className={styles.categoryBadge}>{tc.category}</span></td>
                      <td>
                        <button
                          onClick={() => handleToggleActive(tc)}
                          style={{
                            background: tc.is_active ? 'var(--status-ready-bg)' : 'var(--bg-surface-elevated)',
                            color: tc.is_active ? 'var(--status-ready-text)' : 'var(--text-muted)',
                            border: `1px solid ${tc.is_active ? 'var(--status-ready-border)' : 'var(--border-color)'}`,
                            borderRadius: 'var(--radius-sm)',
                            padding: '0.2rem 0.55rem',
                            fontSize: '0.72rem',
                            fontWeight: 600,
                            cursor: 'pointer',
                          }}>
                          {tc.is_active ? 'Active' : 'Inactive'}
                        </button>
                      </td>
                      <td>
                        <div className={styles.actionBtns}>
                          <button className={`${styles.iconBtn} ${styles.iconBtnDanger}`} onClick={() => handleDelete(tc.id)} title="Delete">
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {/* Versions Panel */}
          {selectedId && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <span className={styles.panelTitle}>
                  <GitBranch size={16} /> Immutable Snapshots
                  {versions.length > 0 && <span className={styles.badge}>{versions.length}</span>}
                </span>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <input className={styles.input} placeholder="Snapshot name (optional)"
                    value={snapshotName} onChange={e => setSnapshotName(e.target.value)}
                    style={{ width: '220px' }} />
                  <button className={`${styles.btn} ${styles.btnPrimary}`}
                    onClick={handleSnapshot} disabled={snapshotting}>
                    {snapshotting ? 'Snapshotting…' : <><GitBranch size={14} /> Snapshot Now</>}
                  </button>
                </div>
              </div>
              <p style={{ fontSize: '0.82rem', color: 'var(--text-muted)', margin: '0 0 1rem' }}>
                Snapshots capture the exact set of active test cases at this moment. They are immutable — evaluations always reference a specific snapshot.
              </p>
              {versions.length === 0 ? (
                <div className={styles.emptyState} style={{ padding: '1.5rem' }}>
                  <p>No snapshots yet. Add test cases and click "Snapshot Now" to create v1.</p>
                </div>
              ) : (
                <div className={styles.versionList}>
                  {versions.map(v => (
                    <div key={v.id} className={styles.versionCard}>
                      <div className={styles.versionInfo}>
                        <span className={styles.versionLabel}>
                          v{v.version_number}{v.name ? ` — ${v.name}` : ''}
                        </span>
                        <span className={styles.versionMeta}>
                          {new Date(v.created_at).toLocaleString()} · Immutable
                        </span>
                      </div>
                      <span className={styles.versionCount}>{v.test_case_count} test cases</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
