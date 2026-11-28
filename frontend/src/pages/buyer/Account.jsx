import React, { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../contexts/AuthContext';
import { PageHeader, Field, Notice, TrustScore, fieldErrors } from '../../components/common';
import { BUSINESS_TYPES, COUNTIES, date } from '../../lib/format';
import './Buyer.css';

/** Shared profile form for manufacturers and suppliers (PUT /users/me). */
export function ProfileForm({ showBusinessType }) {
  const { user, profile, updateMe } = useAuth();
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(false);
  const [trust, setTrust] = useState(null);

  useEffect(() => {
    setForm({
      fullName: user.fullName || '', businessName: user.businessName || '', phoneNumber: user.phoneNumber || '',
      email: user.email || '', county: user.county || 'Nairobi', businessType: profile?.businessType || 'OTHER',
    });
    api.get(`/trust-score/${user.id}`).then((r) => setTrust(r.data)).catch(() => {});
  }, [user, profile]);

  if (!form) return null;
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const errs = fieldErrors(error);

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const body = { ...form, email: form.email || null };
      if (!showBusinessType) delete body.businessType;
      await updateMe(body);
      setSaved(true);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const verified = user.role === 'SUPPLIER' ? profile?.verified : user.isVerified;

  return (
    <>
      {saved && <Notice type="success" onClose={() => setSaved(false)}>Profile updated.</Notice>}
      {error && <Notice type="error">{error.message}</Notice>}
      <div className="two-col-layout">
        <form onSubmit={save} className="parsed-card">
          <div className="parsed-card-header">
            <span className="parsed-card-title">BUSINESS PROFILE</span>
            <span className={`badge ${verified ? 'badge-fulfilled' : 'badge-default'}`}>{verified ? 'VERIFIED' : 'UNVERIFIED'}</span>
          </div>
          <div className="form-grid-2">
            <Field label="Business name" error={errs.businessName}>
              <input className="input-styled" value={form.businessName} onChange={set('businessName')} />
            </Field>
            <Field label="Contact person" error={errs.fullName}>
              <input className="input-styled" required value={form.fullName} onChange={set('fullName')} />
            </Field>
            <Field label="Phone (login & M-Pesa)" error={errs.phoneNumber}>
              <input className="input-styled" required value={form.phoneNumber} onChange={set('phoneNumber')} />
            </Field>
            <Field label="Email" error={errs.email}>
              <input className="input-styled" type="email" value={form.email} onChange={set('email')} />
            </Field>
            <Field label="County" error={errs.county}>
              <select className="input-styled" value={form.county} onChange={set('county')}>
                {COUNTIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </Field>
            {showBusinessType && (
              <Field label="Type of business" error={errs.businessType}>
                <select className="input-styled" value={form.businessType} onChange={set('businessType')}>
                  {Object.entries(BUSINESS_TYPES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </Field>
            )}
          </div>
          <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
            <button type="submit" className="btn-primary" disabled={saving}><Save size={16} /> {saving ? 'Saving…' : 'Save changes'}</button>
          </div>
        </form>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div className="parsed-card">
            <TrustScore score={trust} />
            <p className="muted small">Score = fulfilled ÷ (fulfilled + cancelled) × 100, from orders you completed or abandoned.</p>
          </div>
          <div className="parsed-card">
            <dl className="kv">
              <dt>Account type</dt><dd>{user.accountType === 'SMS_ONLY' ? 'SMS / USSD' : 'App'}</dd>
              <dt>Role</dt><dd>{user.role.toLowerCase()}</dd>
              {profile?.catalogItemCount !== undefined && (<><dt>Live catalog items</dt><dd>{profile.catalogItemCount}</dd></>)}
              <dt>Member since</dt><dd>{date(user.createdAt)}</dd>
            </dl>
          </div>
        </div>
      </div>
    </>
  );
}

export default function BuyerAccount() {
  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Manufacturer workspace', 'Account']} title="BUSINESS PROFILE"
        subtitle="Your company details, M-Pesa number and trust score." />
      <ProfileForm showBusinessType />
    </div>
  );
}
