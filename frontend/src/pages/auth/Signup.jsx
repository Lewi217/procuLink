import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth, homePathFor } from '../../contexts/AuthContext';
import Button from '../../components/ui/Button';
import { Field, Notice, fieldErrors } from '../../components/common';
import { BUSINESS_TYPES, COUNTIES } from '../../lib/format';
import AuthShell from './AuthShell';

const ROLES = [
  { value: 'MANUFACTURER', label: 'Manufacturer', hint: 'I buy raw materials' },
  { value: 'SUPPLIER', label: 'Supplier', hint: 'I sell raw materials' },
];

const Signup = () => {
  const [form, setForm] = useState({
    role: 'MANUFACTURER', fullName: '', businessName: '', phoneNumber: '', email: '',
    county: 'Nairobi', businessType: 'METAL_FABRICATION', password: '', confirm: '',
  });
  const [error, setError] = useState(null);
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const { register } = useAuth();
  const navigate = useNavigate();

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    if (form.password !== form.confirm) {
      setErrors({ confirm: 'Passwords do not match' });
      return;
    }
    setErrors({});
    setLoading(true);
    try {
      const { confirm, ...payload } = form;
      if (!payload.email) delete payload.email;
      if (payload.role !== 'MANUFACTURER') delete payload.businessType;
      const user = await register(payload);
      navigate(homePathFor(user.role), { replace: true });
    } catch (err) {
      setError(err);
      setErrors(fieldErrors(err));
      setLoading(false);
    }
  };

  return (
    <AuthShell title="Create your account" width={520}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginTop: '1rem' }}>
        {error && <Notice type="error" title="Couldn't create account">{error.message}</Notice>}

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
          {ROLES.map((r) => (
            <label key={r.value} className={`option ${form.role === r.value ? 'selected' : ''}`} style={{ alignItems: 'flex-start' }}>
              <span>
                <span style={{ display: 'block', fontWeight: 600 }}>{r.label}</span>
                <span className="muted small">{r.hint}</span>
              </span>
              <input type="radio" name="role" value={r.value} checked={form.role === r.value} onChange={set('role')} style={{ accentColor: 'var(--primary)' }} />
            </label>
          ))}
        </div>

        <div className="form-grid-2">
          <Field label="Your full name" error={errors.fullName}>
            <input className="input-styled" required value={form.fullName} onChange={set('fullName')} placeholder="James Mwangi" />
          </Field>
          <Field label="Business name" error={errors.businessName}>
            <input className="input-styled" value={form.businessName} onChange={set('businessName')} placeholder="Mwangi Metal Works" />
          </Field>
          <Field label="Phone number (M-Pesa)" error={errors.phoneNumber} hint="You'll sign in with this number">
            <input className="input-styled" required inputMode="tel" value={form.phoneNumber} onChange={set('phoneNumber')} placeholder="0712 345 678" />
          </Field>
          <Field label="Email (optional)" error={errors.email}>
            <input className="input-styled" type="email" value={form.email} onChange={set('email')} placeholder="you@business.co.ke" />
          </Field>
          <Field label="County" error={errors.county}>
            <select className="input-styled" value={form.county} onChange={set('county')}>
              {COUNTIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </Field>
          {form.role === 'MANUFACTURER' && (
            <Field label="Type of business" error={errors.businessType}>
              <select className="input-styled" value={form.businessType} onChange={set('businessType')}>
                {Object.entries(BUSINESS_TYPES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
          )}
          <Field label="Password" error={errors.password} hint="At least 8 characters">
            <input className="input-styled" type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={set('password')} />
          </Field>
          <Field label="Confirm password" error={errors.confirm}>
            <input className="input-styled" type="password" required autoComplete="new-password" value={form.confirm} onChange={set('confirm')} />
          </Field>
        </div>

        <Button type="submit" disabled={loading}>{loading ? 'Creating account…' : 'Create account'}</Button>
      </form>
      <div style={{ marginTop: '1.5rem', textAlign: 'center', fontSize: '0.875rem', color: 'var(--text-muted)' }}>
        Already have an account? <Link to="/login" style={{ fontWeight: 500 }}>Sign in</Link>
      </div>
    </AuthShell>
  );
};

export default Signup;
