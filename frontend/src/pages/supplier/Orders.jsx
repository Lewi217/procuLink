import React, { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Truck, PackageCheck, XCircle } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { PageHeader, StatusBadge, Loading, ErrorNotice, Empty, Notice, Modal } from '../../components/common';
import { kes, qty, shortRef, dateTime } from '../../lib/format';
import { Milestones } from '../buyer/Orders';
import '../buyer/Buyer.css';
import './Supplier.css';

const FILTERS = [['', 'All'], ['AWAITING_PAYMENT', 'Awaiting payment'], ['PAID', 'To dispatch'], ['FULFILLED', 'Dispatched'], ['DELIVERED', 'Delivered'], ['CANCELLED', 'Cancelled']];

export default function SupplierOrders() {
  const { orderId } = useParams();
  const navigate = useNavigate();
  const [status, setStatus] = useState('');
  const list = useApi(() => api.get('/orders/supplier', { pageSize: 100 }).then((r) => r.data), []);

  if (list.loading && !list.data) return <div className="supplier-page"><Loading /></div>;
  if (list.error && !list.data) return <div className="supplier-page"><ErrorNotice error={list.error} onRetry={list.reload} /></div>;

  if (orderId) {
    const order = list.data.find((o) => o.id === orderId);
    if (!order) return <div className="supplier-page"><Empty title="Order not found" action={<Link to="/supplier/orders">← All orders</Link>} /></div>;
    return <SupplierOrderDetail order={order} onChanged={list.reload} />;
  }

  const orders = list.data.filter((o) => !status || o.status === status);
  return (
    <div className="supplier-page">
      <PageHeader crumbs={['Supplier workspace', 'Orders']} title="Incoming orders"
        subtitle="Each locked pool becomes one bulk order. Dispatch once it's paid, then mark it delivered." />
      <div className="tabs">
        {FILTERS.map(([v, l]) => (
          <button key={l} className={`tab ${status === v ? 'active' : ''}`} onClick={() => setStatus(v)}>
            {l}<span className="tab-count">{list.data.filter((o) => !v || o.status === v).length}</span>
          </button>
        ))}
      </div>
      {orders.length === 0 ? <Empty title="No orders here">Orders appear when one of your pools locks.</Empty> : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead><tr><th>ORDER</th><th>MATERIAL</th><th>QUANTITY</th><th>BUYERS</th><th>VALUE</th><th>STATUS</th><th /></tr></thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id} style={{ cursor: 'pointer' }} onClick={() => navigate(`/supplier/orders/${o.id}`)}>
                  <td className="mono">{shortRef('ORD', o.id)}</td>
                  <td style={{ fontWeight: 500 }}>{o.item?.name}</td>
                  <td>{qty(o.totalQuantity, o.item?.unit)}</td>
                  <td>{o.contributions?.length}</td>
                  <td style={{ fontWeight: 600 }}>{kes(o.totalAmount)}</td>
                  <td><StatusBadge status={o.status} /></td>
                  <td><span className="action-link">Open →</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function SupplierOrderDetail({ order, onChanged }) {
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [flash, setFlash] = useState(null);
  const [confirmCancel, setConfirmCancel] = useState(false);

  const setStatus = async (status, msg) => {
    setBusy(status);
    setError(null);
    try {
      await api.put(`/orders/${order.id}/status`, { status });
      setFlash(msg);
      setConfirmCancel(false);
      await onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const contribs = order.contributions || [];
  const paid = contribs.filter((c) => c.paymentStatus === 'COMPLETED').length;
  const confirmed = contribs.filter((c) => c.deliveryConfirmed).length;

  return (
    <div className="supplier-page">
      <div className="page-header">
        <Link to="/supplier/orders" className="back-link"><ArrowLeft size={14} /><span>ALL ORDERS</span><span className="sep">/</span>
          <span style={{ color: 'var(--text-main)', fontWeight: 600 }}>{shortRef('ORD', order.id)}</span></Link>
        <div className="page-title-row">
          <h1 className="page-title">{order.item?.name?.toUpperCase()}</h1>
          <StatusBadge status={order.status} />
        </div>
        <p className="page-subtitle">{qty(order.totalQuantity, order.item?.unit)} · {kes(order.totalAmount)} · locked {dateTime(order.lockedAt)}</p>
      </div>

      {flash && <Notice type="success" onClose={() => setFlash(null)}>{flash}</Notice>}
      {error && <Notice type="error">{error.message}</Notice>}

      <Milestones order={order} />

      <div className="row-between">
        <div className="muted">{paid}/{contribs.length} buyers paid · {confirmed}/{contribs.length} confirmed delivery</div>
        <div className="page-actions">
          {order.status === 'AWAITING_PAYMENT' && (
            <span className="muted small">Waiting for buyers to pay via M-Pesa before you dispatch.</span>
          )}
          {order.status === 'PAID' && (
            <button className="btn-primary" disabled={!!busy} onClick={() => setStatus('FULFILLED', 'Marked as dispatched. Buyers can now confirm delivery.')}>
              <Truck size={16} /> {busy === 'FULFILLED' ? 'Saving…' : 'Mark as dispatched'}
            </button>
          )}
          {order.status === 'FULFILLED' && (
            <button className="btn-primary" disabled={!!busy} onClick={() => setStatus('DELIVERED', 'Order marked delivered.')}>
              <PackageCheck size={16} /> {busy === 'DELIVERED' ? 'Saving…' : 'Mark all delivered'}
            </button>
          )}
          {['AWAITING_PAYMENT', 'PAID'].includes(order.status) && (
            <button className="btn-danger" disabled={!!busy} onClick={() => setConfirmCancel(true)}><XCircle size={15} /> Cancel order</button>
          )}
        </div>
      </div>

      <div className="section-header"><h2 className="section-title">Buyers in this order</h2><span className="section-count">{contribs.length}</span></div>
      <div className="table-wrapper">
        <table className="data-table">
          <thead><tr><th>BUYER</th><th>QUANTITY</th><th>AMOUNT</th><th>PAYMENT</th><th>DELIVERY</th></tr></thead>
          <tbody>
            {contribs.map((c) => (
              <tr key={c.id}>
                <td style={{ fontWeight: 600 }}>{c.manufacturerName}</td>
                <td>{qty(c.quantity, order.item?.unit)}</td>
                <td>{kes(c.amountDue)}</td>
                <td><StatusBadge status={c.paymentStatus} /></td>
                <td>{c.deliveryConfirmed ? <span className="badge badge-fulfilled">CONFIRMED {dateTime(c.deliveryConfirmedAt)}</span> : <span className="muted small">—</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {confirmCancel && (
        <Modal title="Cancel this order?" subtitle={shortRef('ORD', order.id)} onClose={() => setConfirmCancel(false)} width={460}>
          <p className="muted">All {contribs.length} buyers' requests will be cancelled and the pool released. Cancelled orders count against your trust score.</p>
          <div className="page-actions" style={{ justifyContent: 'flex-end' }}>
            <button className="btn-secondary" onClick={() => setConfirmCancel(false)}>Keep order</button>
            <button className="btn-danger" disabled={!!busy} onClick={() => setStatus('CANCELLED', 'Order cancelled.')}>{busy ? 'Cancelling…' : 'Cancel order'}</button>
          </div>
        </Modal>
      )}
    </div>
  );
}
