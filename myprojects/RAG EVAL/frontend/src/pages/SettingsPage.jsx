import React from 'react';
import { Settings, Shield, HardDrive, Database, Server } from 'lucide-react';
import Card from '../components/ui/Card';

export default function SettingsPage() {
  return (
    <div>
      <div style={{ marginBottom: '28px' }}>
        <h1 style={{ fontSize: '24px', fontWeight: 700, letterSpacing: '-0.03em' }}>
          Platform Settings & Limits
        </h1>
        <p style={{ color: 'var(--text-secondary)', fontSize: '13px', marginTop: '4px' }}>
          Active security limits, storage policies, and backend isolation constraints.
        </p>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <Card title="Security & ZIP Extraction Sandbox">
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '14px', marginTop: '12px' }}>
            <div style={{ padding: '12px', background: 'var(--bg-input)', borderRadius: 'var(--radius-md)', border: 'var(--border-hairline)' }}>
              <div style={{ color: 'var(--text-muted)', fontSize: '11px', textTransform: 'uppercase' }}>Max Archive Upload</div>
              <div style={{ fontSize: '16px', fontWeight: 600, marginTop: '4px', fontFamily: 'var(--font-mono)' }}>50 MB</div>
            </div>
            <div style={{ padding: '12px', background: 'var(--bg-input)', borderRadius: 'var(--radius-md)', border: 'var(--border-hairline)' }}>
              <div style={{ color: 'var(--text-muted)', fontSize: '11px', textTransform: 'uppercase' }}>Max Uncompressed Size</div>
              <div style={{ fontSize: '16px', fontWeight: 600, marginTop: '4px', fontFamily: 'var(--font-mono)' }}>150 MB</div>
            </div>
            <div style={{ padding: '12px', background: 'var(--bg-input)', borderRadius: 'var(--radius-md)', border: 'var(--border-hairline)' }}>
              <div style={{ color: 'var(--text-muted)', fontSize: '11px', textTransform: 'uppercase' }}>Max File Count</div>
              <div style={{ fontSize: '16px', fontWeight: 600, marginTop: '4px', fontFamily: 'var(--font-mono)' }}>1,000 files</div>
            </div>
            <div style={{ padding: '12px', background: 'var(--bg-input)', borderRadius: 'var(--radius-md)', border: 'var(--border-hairline)' }}>
              <div style={{ color: 'var(--text-muted)', fontSize: '11px', textTransform: 'uppercase' }}>Zip-Slip & Symlinks</div>
              <div style={{ fontSize: '14px', fontWeight: 600, marginTop: '4px', color: 'var(--status-ready-text)' }}>Strictly Blocked</div>
            </div>
          </div>
        </Card>

        <Card title="Environment & Storage">
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '13px', marginTop: '8px', color: 'var(--text-secondary)' }}>
            <div>Database: <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>SQLite (raglens.db via SQLAlchemy)</span></div>
            <div>Storage Root: <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>./storage/ (uploads & extracted)</span></div>
            <div>Static Analysis: <span style={{ color: 'var(--status-ready-text)' }}>Purely Static (AST + Manifests, Zero Arbitrary Execution)</span></div>
            <div>Backend Host: <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>127.0.0.1:8000</span></div>
          </div>
        </Card>
      </div>
    </div>
  );
}
