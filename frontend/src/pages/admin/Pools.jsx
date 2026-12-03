import React, { useState } from 'react';
import { Lock } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { PageHeader, Loading, ErrorNotice, Empty, StatusBadge, PoolBar, Notice, Modal } from '../../components/common';
import { kes, qty, shortRef, dateTime } from '../../lib/format';
import '../buyer/Buyer.css';

const FILTERS = [['OPEN', 'Open'], ['LOCKED', 'Locked'], ['FULFILLED', 'Fulfilled'], ['EXPIRED', 'Expired'], ['', 'All']];

export default function AdminPools() {
  const [status, setStatus] = useState('OPEN');
  const [locking, setLocking] = useState(null);
  const [flash, setFlash] = useState(null);
  const { data, error, loading, reload } = useApi(() => api.get('/admin/pools', { status, pageSize: 100 }).then((r) => r.data), [status]);

  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Admin console', 'Pools']} title="Aggregation pools"
        subtitle="Pools lock automatically at their threshold. Lock one early here to create its order now." />
      {flash && <Notice type="success" onClose={() => setFlash(null)}>{flash}</Notice>}
      <div className="tabs">
        {FILTERS.map(([v, l]) => <button key={l} className={`tab ${status === v ? 'active' : ''}`} onClick={() => setStatus(v)}>{l}</button>)}
      </div>
      <ErrorNotice error={error} onRetry={reload} />
      {loading && !data ? <Loading /> : data && (data.length === 0 ? <Empty title="No pools" /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
          {data.map((p) => (
            <div key={p.id} className="list-card">
              <div className="row-between">
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <span className="rfq-ref">{shortRef('POOL', p.id)}</span>
                  <StatusBadge status={p.status === 'OPEN' ? 'POOLING' : p.status} />
                </div>
                <span className="muted small">{p.supplierName} · opened {dateTime(p.createdAt)}</span>
              </div>
              <div className="row-between">
                <span className="rfq-material" style={{ margin: 0 }}>{p.catalogItemName}</span>
                <span className="strong">{kes(p.totalQuantity * p.bulkPricePerUnit)}</span>
              </div>
              <PoolBar total={p.totalQuantity} threshold={p.thresholdQuantity} unit={p.unit} />
              <div className="row-between">
                <span className="muted small">{p.contributingManufacturerCount} buyer(s){p.lockedAt ? ` · locked ${dateTime(p.lockedAt)}` : ''}</span>
                {p.status === 'OPEN' && p.totalQuantity > 0 && (
                  <button className="btn-secondary btn-sm" onClick={() => setLocking(p)}><Lock size={12} /> Lock now</button>
                )}
              </div>
            </div>
          ))}
        </div>
      ))}
      {locking && <LockModal pool={locking} onClose={() => setLocking(null)} onDone={() => { setLocking(null); setFlash('Pool locked and order created.'); reload(); }} />}
    </div>
  );
}

function LockModal({ pool, onClose, onDone }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const lock = async () => {
    setBusy(true);
    try { await api.post(`/pools/${pool.id}/lock`); onDone(); } catch (err) { setError(err); setBusy(false); }
  };
  return (
    <Modal title={`Lock ${pool.catalogItemName}?`} subtitle={shortRef('POOL', pool.id)} onClose={onClose} width={460}>
      {error && <Notice type="error">{error.message}</Notice>}
      <p className="muted">
        The pool has {qty(pool.totalQuantity, pool.unit)} of {qty(pool.thresholdQuantity, pool.unit)}. Locking now creates an order for
        the current {pool.contributingManufacturerCount} buyer(s) at the bulk price of {kes(pool.bulkPricePerUnit)}/unit, and no one else can join.
      </p>
      <div className="page-actions" style={{ justifyContent: 'flex-end' }}>
        <button className="btn-secondary" onClick={onClose}>Not yet</button>
        <button className="btn-primary" onClick={lock} disabled={busy}><Lock size={14} /> {busy ? 'Locking…' : 'Lock pool'}</button>
      </div>
    </Modal>
  );
}
