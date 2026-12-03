import React from 'react';
import { Layers, Users, MessageSquareText, ShieldCheck } from 'lucide-react';
import Card from '../../components/ui/Card';
import ThemeToggle from '../../components/ThemeToggle';
import './AuthShell.css';

const POINTS = [
  { icon: Users, title: 'Pool your orders', text: 'Small orders combine until they reach the supplier’s wholesale minimum.' },
  { icon: MessageSquareText, title: 'Order in your own words', text: 'Type requests in English, Swahili or Sheng — we turn them into orders.' },
  { icon: ShieldCheck, title: 'Verified records', text: 'Every pooled purchase is recorded, building a history suppliers can trust.' },
];

const AuthShell = ({ title, width = 440, children }) => (
  <div className="auth-shell">
    <div className="auth-theme"><ThemeToggle /></div>

    <aside className="auth-hero" aria-hidden="true">
      <div className="auth-hero-grid" />
      <div className="auth-brand">
        <div className="brand-icon-box"><Layers size={20} /></div>
        <span className="brand-title">JUMUA</span>
      </div>

      <div className="auth-hero-body">
        <h1 className="auth-hero-title">
          Buy raw materials together.<br /><span>Unlock bulk prices.</span>
        </h1>
        <p className="auth-hero-lead">
          The procurement platform for jua kali fabricators, furniture makers and agro-processors.
        </p>

        <div className="auth-pool-card">
          <div className="auth-pool-top">
            <span className="auth-pool-name">Mild steel sheet 1.2mm</span>
            <span className="auth-pool-badge">Pooling</span>
          </div>
          <div className="auth-pool-prices">
            <span className="auth-pool-bulk">KES 690</span>
            <span className="auth-pool-retail">KES 850 retail</span>
          </div>
          <div className="pool-bar"><div className="pool-bar-fill" style={{ width: '72%' }} /></div>
          <div className="auth-pool-meta"><span>86 / 120 sheets · 5 buyers</span><span>72%</span></div>
        </div>

        <ul className="auth-points">
          {POINTS.map(({ icon: Icon, title: t, text }) => (
            <li key={t}>
              <span className="auth-point-icon"><Icon size={18} /></span>
              <div><strong>{t}</strong><p>{text}</p></div>
            </li>
          ))}
        </ul>
      </div>

      <p className="auth-hero-foot">Buy together. Build more.</p>
    </aside>

    <main className="auth-main">
      <div className="auth-form-wrap" style={{ maxWidth: width }}>
        <div className="auth-brand auth-brand--mobile">
          <div className="brand-icon-box"><Layers size={20} /></div>
          <span className="brand-title">JUMUA</span>
        </div>
        <Card title={title}>{children}</Card>
      </div>
    </main>
  </div>
);

export default AuthShell;
