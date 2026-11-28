import React, { useState } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { useAuth, homePathFor } from '../../contexts/AuthContext';
import Input from '../../components/ui/Input';
import Button from '../../components/ui/Button';
import { Notice } from '../../components/common';
import AuthShell from './AuthShell';

const DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true' || (import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE !== 'false');

// Matches backend/app/scripts/seed_demo.py
const DEMO_ACCOUNTS = [
  { label: 'Manufacturer', phone: '0722000001', password: 'Maker@1234' },
  { label: 'Supplier', phone: '0711000001', password: 'Supplier@123' },
  { label: 'Admin', phone: '0700000001', password: 'Admin@1234' },
];

const Login = () => {
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const submit = async (id = identifier, pw = password) => {
    setError(null);
    setLoading(true);
    try {
      const user = await login(id, pw);
      const home = homePathFor(user.role);
      const area = home.split('/')[1]; // buyer | supplier | admin
      const from = location.state?.from;
      navigate(from?.startsWith(`/${area}/`) ? from : home, { replace: true });
    } catch (err) {
      setError(err);
      setLoading(false);
    }
  };

  return (
    <AuthShell title="Welcome back">
      <form onSubmit={(e) => { e.preventDefault(); submit(); }} style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginTop: '1rem' }}>
        {location.state?.reset && !error && (
          <Notice type="success" title="Password updated">Sign in with your new password.</Notice>
        )}
        {error && (
          <Notice type="error" title={error.code === 'ACCOUNT_LOCKED' ? 'Account temporarily locked' : 'Sign in failed'}>
            {error.message}
          </Notice>
        )}
        <Input label="Phone number or email" required autoComplete="username" value={identifier}
          onChange={(e) => setIdentifier(e.target.value)} placeholder="0712 345 678" />
        <Input label="Password" type="password" required autoComplete="current-password" value={password}
          onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
        <div style={{ textAlign: 'right', marginTop: '-0.5rem' }}>
          <Link to="/forgot-password" style={{ fontSize: '0.8125rem' }}>Forgot password?</Link>
        </div>
        <Button type="submit" disabled={loading}>{loading ? 'Signing in…' : 'Sign in'}</Button>
      </form>

      <div style={{ marginTop: '1.5rem', textAlign: 'center', fontSize: '0.875rem', color: 'var(--text-muted)' }}>
        New to JUMUA? <Link to="/signup" style={{ fontWeight: 500 }}>Create an account</Link>
      </div>

      {DEMO_MODE && (
        <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border-color)', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          <span style={{ fontSize: '0.6875rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', textAlign: 'center', letterSpacing: '0.05em' }}>
            Demo accounts
          </span>
          <div className="demo-accounts">
            {DEMO_ACCOUNTS.map((a) => (
              <button key={a.label} type="button" className="demo-btn" disabled={loading}
                onClick={() => { setIdentifier(a.phone); setPassword(a.password); submit(a.phone, a.password); }}>
                {a.label} →
              </button>
            ))}
          </div>
        </div>
      )}
    </AuthShell>
  );
};

export default Login;
