import React from 'react';
import { FolderCode } from 'lucide-react';
import styles from './EmptyState.module.css';

export default function EmptyState({
  icon: Icon = FolderCode,
  title = 'No items found',
  description = 'Get started by creating or uploading your first RAG project.',
  action
}) {
  return (
    <div className={styles.container}>
      <div className={styles.iconWrapper}>
        <Icon size={28} />
      </div>
      <h3 className={styles.title}>{title}</h3>
      <p className={styles.description}>{description}</p>
      {action && <div>{action}</div>}
    </div>
  );
}
