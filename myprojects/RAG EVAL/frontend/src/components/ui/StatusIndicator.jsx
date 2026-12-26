import React from 'react';
import styles from './StatusIndicator.module.css';

export default function StatusIndicator({ status = 'created' }) {
  const normalized = status.toLowerCase();
  
  const labels = {
    created: 'Created',
    uploading: 'Uploading...',
    extracting: 'Extracting...',
    analyzing: 'Analyzing...',
    ready: 'Ready',
    needs_config: 'Needs Config',
    failed: 'Failed',
    archived: 'Archived'
  };

  const label = labels[normalized] || status;

  return (
    <div className={styles.container}>
      <span className={`${styles.dot} ${styles[normalized] || styles.created}`} />
      <span>{label}</span>
    </div>
  );
}
