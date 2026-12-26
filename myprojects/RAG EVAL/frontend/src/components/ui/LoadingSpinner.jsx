import React from 'react';

export default function LoadingSpinner({ size = 28, message = 'Loading...' }) {
  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '48px 24px',
      gap: '16px',
      color: 'var(--text-secondary)'
    }}>
      <div style={{
        width: `${size}px`,
        height: `${size}px`,
        border: '2px solid rgba(255, 255, 255, 0.1)',
        borderTopColor: 'var(--accent-primary)',
        borderRadius: '50%',
        animation: 'spin 0.8s linear infinite'
      }} />
      {message && <span style={{ fontSize: '13px', fontWeight: 500 }}>{message}</span>}
      <style>{`
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
}
