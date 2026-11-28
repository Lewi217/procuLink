import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, Pencil, Trash2 } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import {
  PageHeader, PoolBar, StatusBadge, Loading, ErrorNotice, Empty, Modal, Field, Notice, fieldErrors,
} from '../../components/common';
import { qty, kes, shortRef, dateTime, unitLabel } from '../../lib/format';
import { loadPoolsFor } from './Overview';
import './Buyer.css';

const TABS = [
  { key: 'active', label: 'Active', match: ['PARSED', 'POOLING'] },
  { key: 'locked', label: 'Locked', match: ['LOCKED'] },
  { key: 'fulfilled', label: 'Fulfilled', match: ['FULFILLED'] },
  { key: 'cancelled', label: 'Cancelled', match: ['CANCELLED'] },
  { key: 'all', label: 'All', match: null },
];

export default function MyRfqs() {
  const navigate = useNavigate();
  const [tab, setTab] = useState('active');
  const [editing, setEditing] = useState(null);
  const [cancelling, setCancelling] = useState(null);
  const [flash, setFlash] = useState(null);

  const { data, error, loading, reload } = useApi(async () => {
    const [rfqs, orders] = await Promise.all([
      api.get('/rfq/mine', { pageSize: 100 }),
      api.get('/orders/mine', { pageSize: 100 }),
    ]);
    const orderByRfq = {};
    orders.data.forEach((o) => { if (o.myContribution) orderByRfq[o.myContribution.rfqId] = o; });
    return { rfqs: rfqs.data, pools: await loadPoolsFor(rfqs.data), orderByRfq };
  }, []);

  const counts = useMemo(() => {
    const c = {};
    TABS.forEach((t) => { c[t.key] = data ? data.rfqs.filter((r) => !t.match || t.match.includes(r.status)).length : 0; });
    return c;
  }, [data]);

  const shown = data ? data.rfqs.filter((r) => { const t = TABS.find((x) => x.key === tab); return !t.match || t.match.includes(r.status); }) : [];

  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Manufacturer workspace', 'RFQs']} title="MY RFQs"
        subtitle="Every request you've made, and how close each pool is to the bulk price."
        actions={<button className="btn-primary" onClick={() => navigate('/buyer/rfqs/new')}><Plus size={16} /> New RFQ</button>} />

      {flash && <Notice type="success" onClose={() => setFlash(null)}>{flash}</Notice>}

      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.key} role="tab" aria-selected={tab === t.key} className={`tab ${tab === t.key ? 'active' : ''}`} onClick={() => setTab(t.key)}>
            {t.label}<span className="tab-count">{counts[t.key]}</span>
          </button>
        ))}
      </div>

      <ErrorNotice error={error} onRetry={reload} />
      {loading && !data ? <Loading /> : data && (
        shown.length === 0 ? (
          <Empty title="Nothing here" action={tab === 'active' && <button className="btn-primary" onClick={() => navigate('/buyer/rfqs/new')}><Plus size={16} /> Request material</button>}>
            {tab === 'active' ? 'You have no requests waiting in a pool.' : 'No RFQs with this status.'}
          </Empty>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            {shown.map((r) => {
              const pool = data.pools[r.poolId];
              const order = data.orderByRfq[r.id];
              const editable = ['PARSED', 'POOLING'].includes(r.status);
              return (
                <div key={r.id} className="list-card">
                  <div className="row-between">
                    <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                      <span className="rfq-ref">{shortRef('RFQ', r.id)}</span>
                      <StatusBadge status={r.status} label={r.status === 'FULFILLED' ? 'Fulfilled' : undefined} />
                    </div>
                    <span className="muted small">{dateTime(r.createdAt)} · via {r.inputChannel.replace('APP_', 'app ').toLowerCase()}</span>
                  </div>
                  <div className="row-between">
                    <h3 className="rfq-material" style={{ margin: 0 }}>{r.parsed.material}</h3>
                    <span className="strong">{qty(r.parsed.quantity, r.parsed.unit)}</span>
                  </div>
                  <p className="muted" style={{ fontStyle: 'italic' }}>"{r.rawText}"</p>
                  {r.parsed.notes && <p className="muted small">Notes: {r.parsed.notes}</p>}
                  {pool && r.status === 'POOLING' && (
                    <PoolBar total={pool.totalQuantity} threshold={pool.thresholdQuantity} unit={pool.unit} />
                  )}
                  <div className="row-between">
                    <span className="muted small">
                      {pool ? `${pool.supplierName} · ${kes(pool.bulkPricePerUnit)}/${unitLabel(pool.unit, 1)} bulk · ${pool.contributingManufacturerCount} buyer(s)` : ''}
                    </span>
                    <div className="page-actions">
                      {editable && (
                        <>
                          <button className="btn-secondary btn-sm" onClick={() => setEditing(r)}><Pencil size={13} /> Edit</button>
                          <button className="btn-danger btn-sm" onClick={() => setCancelling(r)}><Trash2 size={13} /> Cancel</button>
                        </>
                      )}
                      {order && <Link className="btn-primary btn-sm" to={`/buyer/orders/${order.id}`}>View order →</Link>}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )
      )}

      {editing && (
        <EditRfqModal rfq={editing} onClose={() => setEditing(null)}
          onSaved={(updated) => {
            setEditing(null);
            setFlash(updated.status === 'LOCKED' ? 'Updated — your change filled the pool and it has locked!' : 'RFQ updated. The pool total has been adjusted.');
            reload();
          }} />
      )}
      {cancelling && (
        <CancelRfqModal rfq={cancelling} onClose={() => setCancelling(null)}
          onDone={() => { setCancelling(null); setFlash('RFQ cancelled and removed from the pool.'); reload(); }} />
      )}
    </div>
  );
}

function EditRfqModal({ rfq, onClose, onSaved }) {
  const [quantity, setQuantity] = useState(String(rfq.parsed.quantity || ''));
  const [notes, setNotes] = useState(rfq.parsed.notes || '');
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const res = await api.put(`/rfq/${rfq.id}`, { quantity: Number(quantity), notes });
      onSaved(res.data);
    } catch (err) {
      setError(err);
      setSaving(false);
    }
  };

  return (
    <Modal title={`Edit ${rfq.parsed.material}`} subtitle={shortRef('RFQ', rfq.id)} onClose={onClose}>
      <form onSubmit={save} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {error && <Notice type="error">{error.message}</Notice>}
        <Field label={`Quantity (${unitLabel(rfq.parsed.unit)})`} error={fieldErrors(error).quantity}>
          <input type="number" min={1} required className="input-styled" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
        </Field>
        <Field label="Notes">
          <textarea rows={3} className="input-styled" value={notes} onChange={(e) => setNotes(e.target.value)} />
        </Field>
        <button className="btn-primary" style={{ justifyContent: 'center' }} disabled={saving}>{saving ? 'Saving…' : 'Save changes'}</button>
      </form>
    </Modal>
  );
}

function CancelRfqModal({ rfq, onClose, onDone }) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const cancel = async () => {
    setBusy(true);
    try {
      await api.del(`/rfq/${rfq.id}`);
      onDone();
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  };
  return (
    <Modal title="Cancel this RFQ?" subtitle={shortRef('RFQ', rfq.id)} onClose={onClose} width={440}>
      {error && <Notice type="error">{error.message}</Notice>}
      <p className="muted">Your {qty(rfq.parsed.quantity, rfq.parsed.unit)} of {rfq.parsed.material} will be removed from the pool. This can't be undone.</p>
      <div className="page-actions" style={{ justifyContent: 'flex-end' }}>
        <button className="btn-secondary" onClick={onClose}>Keep it</button>
        <button className="btn-danger" onClick={cancel} disabled={busy}>{busy ? 'Cancelling…' : 'Yes, cancel RFQ'}</button>
      </div>
    </Modal>
  );
}
