import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiClient } from '../../api/client';
import Button from '../../components/ui/Button';
import { Field, Notice, fieldErrors } from '../../components/common';
import AuthShell from './AuthShell';

const ForgotPassword = () => {
  const [step, setStep] = useState(1);
  const [phoneNumber, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [devOtp, setDevOtp] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const requestCode = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiClient('/auth/forgot-password', { method: 'POST', auth: false, body: { phoneNumber } });
      setDevOtp(res.meta?.devOtp || null);
      setStep(2);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  const reset = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await apiClient('/auth/reset-password', { method: 'POST', auth: false, body: { phoneNumber, otp, newPassword } });
      navigate('/login', { replace: true, state: { reset: true } });
    } catch (err) {
      setError(err);
      setLoading(false);
    }
  };

  const errs = fieldErrors(error);

  return (
    <AuthShell title="Reset your password">
      {error && <div style={{ marginTop: '1rem' }}><Notice type="error">{error.message}</Notice></div>}
      {step === 1 ? (
        <form onSubmit={requestCode} style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginTop: '1rem' }}>
          <p className="muted">Enter the phone number on your account. We'll send you a 6-digit code.</p>
          <Field label="Phone number" error={errs.phoneNumber}>
            <input className="input-styled" required inputMode="tel" value={phoneNumber} onChange={(e) => setPhone(e.target.value)} placeholder="0712 345 678" />
          </Field>
          <Button type="submit" disabled={loading}>{loading ? 'Sending…' : 'Send reset code'}</Button>
        </form>
      ) : (
        <form onSubmit={reset} style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginTop: '1rem' }}>
          <Notice type="info" title="Check your phone">If {phoneNumber} is registered, a code is on its way. It expires in 10 minutes.</Notice>
          {devOtp && (
            <Notice type="warning" title="Development mode">
              SMS delivery isn't connected yet. Your code is <strong style={{ fontFamily: 'var(--font-mono)' }}>{devOtp}</strong>
            </Notice>
          )}
          <Field label="6-digit code" error={errs.otp}>
            <input className="input-styled" required inputMode="numeric" maxLength={8} value={otp} onChange={(e) => setOtp(e.target.value.trim())} style={{ letterSpacing: '0.3em', fontFamily: 'var(--font-mono)' }} />
          </Field>
          <Field label="New password" error={errs.newPassword} hint="At least 8 characters">
            <input className="input-styled" type="password" required minLength={8} autoComplete="new-password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
          </Field>
          <Button type="submit" disabled={loading}>{loading ? 'Updating…' : 'Set new password'}</Button>
          <button type="button" className="btn-text-action" onClick={() => { setStep(1); setError(null); }}>← Use a different number</button>
        </form>
      )}
      <div style={{ marginTop: '1.5rem', textAlign: 'center', fontSize: '0.875rem' }}><Link to="/login">Back to sign in</Link></div>
    </AuthShell>
  );
};

export default ForgotPassword;
