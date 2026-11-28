import React from 'react';
import { Layers } from 'lucide-react';
import Card from '../../components/ui/Card';
import ThemeToggle from '../../components/ThemeToggle';

const AuthShell = ({ title, width = 420, children }) => (
  <div style={{ display: 'flex', minHeight: '100vh', alignItems: 'center', justifyContent: 'center', padding: '2rem 1rem', position: 'relative' }}>
    <div style={{ position: 'absolute', top: 16, right: 16 }}><ThemeToggle /></div>
    <div style={{ maxWidth: width, width: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'center', marginBottom: '0.5rem', color: 'var(--primary)', gap: '0.5rem', alignItems: 'center' }}>
        <Layers size={32} />
        <span style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-main)', fontFamily: 'var(--font-display)', letterSpacing: '0.04em' }}>JUMUA</span>
      </div>
      <p style={{ textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.8125rem', marginBottom: '1.5rem' }}>
        Buy raw materials together. Unlock bulk prices.
      </p>
      <Card title={title}>{children}</Card>
    </div>
  </div>
);

export default AuthShell;
