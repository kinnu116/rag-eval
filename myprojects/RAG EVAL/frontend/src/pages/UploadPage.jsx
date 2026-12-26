import React, { useState, useRef } from 'react';
import { UploadCloud, FileArchive, CheckCircle2, AlertCircle, ArrowRight, X } from 'lucide-react';
import { createProject, uploadProjectZip } from '../services/api';
import Button from '../components/ui/Button';
import styles from './UploadPage.module.css';

export default function UploadPage({ onNavigate, onSelectProject }) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [file, setFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  
  // Stages: 'idle' | 'uploading' | 'extracting' | 'analyzing' | 'detecting' | 'ready' | 'error'
  const [stage, setStage] = useState('idle');
  const [uploadPercent, setUploadPercent] = useState(0);
  const [errorMessage, setErrorMessage] = useState(null);
  const [uploadedProjectId, setUploadedProjectId] = useState(null);

  const fileInputRef = useRef(null);

  const stagesList = [
    { id: 'uploading', label: 'Uploading ZIP Archive' },
    { id: 'extracting', label: 'Extracting & Verifying Sandbox' },
    { id: 'analyzing', label: 'Analyzing Codebase & AST' },
    { id: 'detecting', label: 'Detecting Architecture & Compatibility' },
    { id: 'ready', label: 'Ready for Review' },
  ];

  const getStageIndex = (currentStage) => {
    switch (currentStage) {
      case 'uploading': return 0;
      case 'extracting': return 1;
      case 'analyzing': return 2;
      case 'detecting': return 3;
      case 'ready': return 4;
      default: return -1;
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const droppedFile = e.dataTransfer.files[0];
      validateAndSetFile(droppedFile);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const validateAndSetFile = (selectedFile) => {
    setErrorMessage(null);
    if (!selectedFile.name.toLowerCase().endsWith('.zip')) {
      setErrorMessage('Please upload a valid .zip archive.');
      return;
    }
    const maxBytes = 50 * 1024 * 1024;
    if (selectedFile.size > maxBytes) {
      setErrorMessage('ZIP archive exceeds the maximum limit of 50 MB.');
      return;
    }
    setFile(selectedFile);
    if (!name.trim()) {
      // Auto-populate project name from filename
      const baseName = selectedFile.name.replace(/\.zip$/i, '');
      setName(baseName);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setErrorMessage('Project name is required.');
      return;
    }
    if (!file) {
      setErrorMessage('Please select a project ZIP file to upload.');
      return;
    }

    try {
      setErrorMessage(null);
      setStage('uploading');
      setUploadPercent(0);

      // 1. Create project
      const newProj = await createProject({
        name: name.trim(),
        description: description.trim() || undefined
      });
      setUploadedProjectId(newProj.id);

      // 2. Upload with progress
      // We simulate staged progress feedback across the synchronous extraction and analysis calls
      const uploadPromise = uploadProjectZip(newProj.id, file, (percent) => {
        setUploadPercent(percent);
        if (percent >= 100) {
          setStage('extracting');
          setTimeout(() => setStage('analyzing'), 600);
          setTimeout(() => setStage('detecting'), 1200);
        }
      });

      const result = await uploadPromise;
      setStage('ready');

      // Auto-navigate after brief confirmation
      setTimeout(() => {
        onSelectProject(newProj.id);
        onNavigate('analysis');
      }, 1000);

    } catch (err) {
      setStage('error');
      setErrorMessage(err.message || 'An unexpected error occurred during upload.');
    }
  };

  const currentStageIndex = getStageIndex(stage);

  return (
    <div className={styles.container}>
      <div className={styles.header}>
        <h1>Upload Target RAG Project</h1>
        <p>Upload a complete RAG system codebase (.zip) to analyze its architecture and query interface.</p>
      </div>

      <div className={styles.card}>
        {errorMessage && (
          <div style={{
            padding: '14px 16px',
            background: 'rgba(239, 68, 68, 0.1)',
            border: '1px solid rgba(239, 68, 68, 0.3)',
            borderRadius: 'var(--radius-md)',
            color: 'var(--status-failed-text)',
            marginBottom: '20px',
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            fontSize: '13px'
          }}>
            <AlertCircle size={18} style={{ flexShrink: 0 }} />
            <span>{errorMessage}</span>
          </div>
        )}

        {stage === 'idle' || stage === 'error' ? (
          <form onSubmit={handleSubmit}>
            <div className={styles.formGroup}>
              <label className={styles.label}>Project Name</label>
              <input
                type="text"
                className={styles.input}
                placeholder="e.g. Healthcare Q&A RAG"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>

            <div className={styles.formGroup}>
              <label className={styles.label}>Description (optional)</label>
              <textarea
                className={styles.input}
                rows={3}
                placeholder="Brief notes about this RAG system (e.g. Chroma + OpenAI + LangChain)..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>

            <div className={styles.formGroup}>
              <label className={styles.label}>Project ZIP Archive</label>
              <input
                type="file"
                ref={fileInputRef}
                style={{ display: 'none' }}
                accept=".zip"
                onChange={handleFileChange}
              />

              {!file ? (
                <div
                  className={`${styles.dropzone} ${isDragging ? styles.dropzoneActive : ''}`}
                  onDragOver={handleDragOver}
                  onDragLeave={handleDragLeave}
                  onDrop={handleDrop}
                  onClick={() => fileInputRef.current?.click()}
                >
                  <div className={styles.dropzoneIcon}>
                    <UploadCloud size={24} />
                  </div>
                  <div>
                    <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                      Click to upload
                    </span>{' '}
                    <span style={{ color: 'var(--text-muted)' }}>or drag and drop</span>
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                    Standard ZIP archive (Max 50 MB, up to 1,000 files)
                  </div>
                </div>
              ) : (
                <div className={styles.fileSelected}>
                  <div className={styles.fileInfo}>
                    <FileArchive size={18} color="var(--accent-primary-light)" />
                    <span>{file.name}</span>
                    <span style={{ color: 'var(--text-muted)' }}>
                      ({(file.size / (1024 * 1024)).toFixed(2)} MB)
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setFile(null)}
                    style={{ color: 'var(--text-muted)', cursor: 'pointer' }}
                  >
                    <X size={16} />
                  </button>
                </div>
              )}
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px', marginTop: '28px' }}>
              <Button variant="outline" onClick={() => onNavigate('projects')}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" icon={UploadCloud} disabled={!file || !name.trim()}>
                Upload & Analyze Architecture
              </Button>
            </div>
          </form>
        ) : (
          <div className={styles.stagesContainer}>
            <div style={{ marginBottom: '16px', fontWeight: 600, fontSize: '15px' }}>
              Processing: {name}
            </div>

            <div className={styles.stageList}>
              {stagesList.map((stg, idx) => {
                const isPassed = currentStageIndex > idx;
                const isCurrent = currentStageIndex === idx;
                const rowClass = isPassed
                  ? styles.stageCompleted
                  : isCurrent
                  ? styles.stageActive
                  : '';

                return (
                  <div key={stg.id} className={`${styles.stageRow} ${rowClass}`}>
                    <div className={styles.stageBullet}>
                      {isPassed ? <CheckCircle2 size={14} /> : idx + 1}
                    </div>
                    <span style={{
                      fontWeight: isCurrent ? 600 : 400,
                      color: isCurrent ? 'var(--text-primary)' : isPassed ? 'var(--status-ready-text)' : 'var(--text-muted)'
                    }}>
                      {stg.label}
                    </span>
                  </div>
                );
              })}
            </div>

            {stage === 'uploading' && (
              <div className={styles.progressBar}>
                <div className={styles.progressFill} style={{ width: `${uploadPercent}%` }} />
              </div>
            )}

            {stage === 'ready' && (
              <div style={{ marginTop: '20px', display: 'flex', justifyContent: 'flex-end' }}>
                <Button
                  variant="primary"
                  icon={ArrowRight}
                  onClick={() => {
                    onSelectProject(uploadedProjectId);
                    onNavigate('analysis');
                  }}
                >
                  View Analysis Report
                </Button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
