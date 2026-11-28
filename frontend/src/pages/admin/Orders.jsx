import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { PageHeader, Loading, ErrorNotice, Empty, StatusBadge, Notice } from '../../components/common';
import { kes, qty, shortRef, dateTime } from '../../lib/format';
import '../buyer/Buyer.css';

const FILTERS = [['', 'All'], ['AWAITING_PAYMENT', 'Awaiting payment'], ['PAID', 'Paid'], ['FULFILLED', 'Dispatched'], ['DELIVERED', 'Delivered'], ['CANCELLED', 'Cancelled']];
const NEXT = {
  AWAITING_PAYMENT: [['PAID', 'Mark paid'], ['CANCELLED', 'Cancel']],
  PAID: [['FULFILLED', 'Mark dispatched'], ['CANCELLED', 'Cancel']],
  FULFILLED: [['DELIVERED', 'Mark delivered'], ['CANCELLED', 'Cancel']],
};

export default function AdminOrders() {
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [flash, setFlash] = useState(null);
  const { data, error: loadError, loading, reload } = useApi(() => api.get('/admin/orders', { status, pageSize: 100 }).then((r) => r.data), [status]);

  const change = async (o, next) => {
    if (next === 'CANCELLED' && !window.confirm(`Cancel ${shortRef('ORD', o.id)}? All buyers' requests will be cancelled.`)) return;
    setBusy(o.id);
    setError(null);
    try {
      await api.put(`/orders/${o.id}/status`, { status: next });
      setFlash(`${shortRef('ORD', o.id)} → ${next.replace('_', ' ').toLowerCase()}`);
      await reload();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Admin console', 'Orders']} title="ALL ORDERS" subtitle="Monitor fulfilment and override order status when needed." />
      <Notice type="warning" title="Payments not connected yet">
        Until M-Pesa (PayHero) is integrated, use “Mark paid” to move an order past payment for testing and demos.
      </Notice>
      {flash && <Notice type="success" onClose={() => setFlash(null)}>{flash}</Notice>}
      {error && <Notice type="error" onClose={() => setError(null)}>{error.message}</Notice>}
      <div className="tabs">
        {FILTERS.map(([v, l]) => <button key={l} className={`tab ${status === v ? 'active' : ''}`} onClick={() => setStatus(v)}>{l}</button>)}
      </div>
      <ErrorNotice error={loadError} onRetry={reload} />
      {loading && !data ? <Loading /> : data && (data.length === 0 ? <Empty title="No orders" /> : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead><tr><th>ORDER</th><th>MATERIAL</th><th>SUPPLIER</th><th>QTY</th><th>VALUE</th><th>BUYERS</th><th>CREATED</th><th>STATUS</th><th>ACTIONS</th></tr></thead>
            <tbody>
              {data.map((o) => (
                <tr key={o.id}>
                  <td className="mono">{shortRef('ORD', o.id)}</td>
                  <td style={{ fontWeight: 500 }}>{o.item?.name}</td>
                  <td>{o.supplierName}</td>
                  <td>{qty(o.totalQuantity, o.item?.unit)}</td>
                  <td style={{ fontWeight: 600 }}>{kes(o.totalAmount)}</td>
                  <td>{o.contributions?.length}</td>
                  <td>{dateTime(o.createdAt)}</td>
                  <td><StatusBadge status={o.status} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                      {(NEXT[o.status] || []).map(([next, label]) => (
                        <button key={next} disabled={busy === o.id} className={next === 'CANCELLED' ? 'btn-danger btn-sm' : 'btn-secondary btn-sm'} onClick={() => change(o, next)}>
                          {label}
                        </button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}
