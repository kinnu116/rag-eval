import React from 'react';
import styles from './Badge.module.css';

export default function Badge({
  children,
  variant = 'default',
  icon: Icon,
  className = ''
}) {
  const isUndetected = children === 'not detected' || children === 'unknown' || variant === 'undetected';
  const resolvedVariant = isUndetected ? 'undetected' : variant;

  return (
    <span className={`${styles.badge} ${styles[resolvedVariant] || styles.default} ${className}`}>
      {Icon && <Icon size={12} />}
      <span>{children}</span>
    </span>
  );
}
