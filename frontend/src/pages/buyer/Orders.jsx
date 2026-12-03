import React, { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Smartphone, PackageCheck } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { PageHeader, StatusBadge, Loading, ErrorNotice, Empty, Notice } from '../../components/common';
import { kes, qty, shortRef, dateTime, unitLabel } from '../../lib/format';
import './Buyer.css';

/** Milestones derived from the order's real status. */
export function milestones(order) {
  const s = order.status;
  const rank = { AWAITING_PAYMENT: 1, PAID: 2, FULFILLED: 3, DELIVERED: 4, CANCELLED: -1 }[s];
  const mine = order.myContribution;
  return [
    { title: 'Pooled', done: true, when: 'Threshold reached', detail: order.contributions
      ? `${qty(order.totalQuantity, order.item?.unit)} from ${order.contributions.length} buyer(s)`
      : `${qty(order.totalQuantity, order.item?.unit)} pooled` },
    { title: 'Locked', done: true, when: dateTime(order.lockedAt), detail: `Bulk price ${kes(order.item?.bulkPricePerUnit)}/${unitLabel(order.item?.unit, 1)}` },
    { title: 'Paid', done: rank >= 2, active: rank === 1, when: rank >= 2 ? 'Payment complete' : rank === 1 ? 'NEXT STEP' : '—', detail: rank === 1 ? 'Awaiting payment from all buyers' : 'M-Pesa' },
    { title: 'Dispatched', done: rank >= 3, active: rank === 2, when: rank >= 3 ? 'Supplier dispatched' : 'After payment', detail: `${order.supplierName} prepares the order` },
    { title: 'Delivered', done: rank >= 4 || mine?.deliveryConfirmed, active: rank === 3 && !mine?.deliveryConfirmed, when: mine?.deliveryConfirmed ? dateTime(mine.deliveryConfirmedAt) : 'Confirm on receipt', detail: 'You confirm you received it' },
  ];
}

export function Milestones({ order }) {
  const steps = milestones(order);
  const done = steps.filter((x) => x.done).length;
  if (order.status === 'CANCELLED') {
    return <Notice type="error" title="This order was cancelled">The pool was released. Any pending payment was cancelled.</Notice>;
  }
  return (
    <div className="milestones-card">
      <div className="milestones-top-header">
        <span className="milestones-title">Order milestones</span>
        <span className="milestones-ratio">{done} / {steps.length} COMPLETE</span>
      </div>
      <div className="stepper-horizontal">
        {steps.map((st, i) => (
          <React.Fragment key={st.title}>
            {i > 0 && <div className={`stepper-connector ${st.done ? 'completed' : ''}`} />}
            <div className={`stepper-node ${st.done ? 'completed' : st.active ? 'active' : 'pending'}`}>
              <div className={`node-icon-box ${st.done ? 'completed' : st.active ? 'active-outline' : 'pending'}`}>
                {st.done ? <Check size={14} strokeWidth={3} /> : String(i + 1).padStart(2, '0')}
              </div>
              <div className="node-content">
                <span className="node-step-title">{st.title}</span>
                <span className={`node-timestamp ${st.active ? 'node-action-accent' : ''}`}>{st.when}</span>
                <span className="node-detail">{st.detail}</span>
              </div>
            </div>
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}

export default function BuyerOrders() {
  const { orderId } = useParams();
  const navigate = useNavigate();
  const list = useApi(() => api.get('/orders/mine', { pageSize: 100 }).then((r) => r.data), []);

  if (list.loading && !list.data) return <div className="buyer-page"><Loading /></div>;
  if (list.error && !list.data) return <div className="buyer-page"><ErrorNotice error={list.error} onRetry={list.reload} /></div>;

  const orders = list.data;
  if (orderId) {
    const order = orders.find((o) => o.id === orderId);
    if (!order) return <div className="buyer-page"><Empty title="Order not found" action={<Link to="/buyer/orders">← All orders</Link>} /></div>;
    return <OrderDetail order={order} onChanged={list.reload} />;
  }

  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Manufacturer workspace', 'Orders']} title="Your orders"
        subtitle="Pools that reached the bulk threshold become orders. Track payment, dispatch and delivery here." />
      {orders.length === 0 ? (
        <Empty title="No orders yet" action={<Link className="btn-primary" to="/buyer/rfqs/new">Request material →</Link>}>
          When a pool you joined locks, your order appears here.
        </Empty>
      ) : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead><tr><th>ORDER</th><th>MATERIAL</th><th>SUPPLIER</th><th>YOUR QTY</th><th>YOUR TOTAL</th><th>STATUS</th><th /></tr></thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id} style={{ cursor: 'pointer' }} onClick={() => navigate(`/buyer/orders/${o.id}`)}>
                  <td className="mono">{shortRef('ORD', o.id)}</td>
                  <td style={{ fontWeight: 500 }}>{o.item?.name}</td>
                  <td>{o.supplierName}</td>
                  <td>{qty(o.myContribution?.quantity, o.item?.unit)}</td>
                  <td style={{ fontWeight: 600 }}>{kes(o.myContribution?.amountDue)}</td>
                  <td><StatusBadge status={o.status} /></td>
                  <td><span className="action-link">Track →</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function OrderDetail({ order, onChanged }) {
  const mine = order.myContribution;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [flash, setFlash] = useState(null);
  const canConfirm = mine && !mine.deliveryConfirmed && ['FULFILLED', 'DELIVERED'].includes(order.status);
  const retailTotal = order.item ? order.item.retailPricePerUnit * (mine?.quantity || 0) : 0;

  const confirmDelivery = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/orders/${order.id}/contributions/${mine.id}/confirm-delivery`);
      setFlash('Delivery confirmed. Thanks — this improves your trust score.');
      await onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="buyer-page">
      <div className="page-header">
        <Link to="/buyer/orders" className="back-link"><ArrowLeft size={14} /><span>ALL ORDERS</span><span className="sep">/</span>
          <span style={{ color: 'var(--text-main)', fontWeight: 600 }}>{shortRef('ORD', order.id)}</span></Link>
        <div className="page-title-row">
          <h1 className="page-title">Track your order</h1>
          <div className="order-status-badge-group">
            <span className="mono-ref">{shortRef('ORD', order.id)}</span>
            <StatusBadge status={order.status} />
          </div>
        </div>
      </div>

      {flash && <Notice type="success" onClose={() => setFlash(null)}>{flash}</Notice>}
      {error && <Notice type="error">{error.message}</Notice>}

      <Milestones order={order} />

      <div className="two-col-layout">
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div className="order-details-box">
            <div className="card-top-header-sub"><span>ORDER DETAILS</span><span className="sep">/</span><span>{shortRef('ORD', order.id)}</span></div>
            <h2 className="order-item-title">{order.item?.name}</h2>
            <p className="order-item-spec">Bulk order of {qty(order.totalQuantity, order.item?.unit)} · {kes(order.totalAmount)} total</p>
            <div className="order-item-qty">Your share: {qty(mine?.quantity, order.item?.unit)}</div>
            <div className="order-supplier-row">
              <span className="order-field-label">Supplier</span>
              <span className="order-field-val" style={{ fontWeight: 600 }}>{order.supplierName}</span>
            </div>
          </div>

          <div className="order-delivery-box">
            <h3 className="card-subhead">Delivery &amp; fulfilment</h3>
            {canConfirm ? (
              <>
                <p className="muted">The supplier has dispatched this order. Once your {qty(mine.quantity, order.item?.unit)} arrives, confirm it here.</p>
                <button className="btn-primary" onClick={confirmDelivery} disabled={busy} style={{ alignSelf: 'flex-start' }}>
                  <PackageCheck size={16} /> {busy ? 'Confirming…' : 'I received my order'}
                </button>
              </>
            ) : mine?.deliveryConfirmed ? (
              <Notice type="success" title="Delivery confirmed">Received on {dateTime(mine.deliveryConfirmedAt)}.</Notice>
            ) : (
              <p className="delivery-hint-note">
                {order.status === 'CANCELLED' ? 'No delivery — the order was cancelled.' : 'The supplier prepares your share after all buyers have paid.'}
              </p>
            )}
          </div>
        </div>

        <div className="payment-due-card">
          <div className="payment-card-header">
            <span className="payment-card-title">{mine?.paymentStatus === 'COMPLETED' ? 'Payment' : 'Payment due'}</span>
            <StatusBadge status={mine?.paymentStatus} />
          </div>
          <div className="payment-line-items">
            <div className="payment-line">
              <span>{qty(mine?.quantity, order.item?.unit)} × {kes(order.item?.bulkPricePerUnit)}</span>
              <span className="payment-amount">{kes(mine?.amountDue)}</span>
            </div>
            <div className="payment-line muted">
              <span>At retail you'd pay</span>
              <span style={{ textDecoration: 'line-through' }}>{kes(retailTotal)}</span>
            </div>
          </div>
          <div className="payment-divider" />
          <div className="payment-total-block">
            <span className="payment-vat-label">Your total · you save {kes(retailTotal - (mine?.amountDue || 0))}</span>
            <div className="payment-total-big">{kes(mine?.amountDue)}</div>
          </div>
          {mine?.paymentStatus === 'COMPLETED' || order.status !== 'AWAITING_PAYMENT' ? (
            order.status !== 'CANCELLED' && (
              <div className="payment-completed-banner"><Check size={20} color="#10B981" /><span>Order paid · released to supplier</span></div>
            )
          ) : (
            <>
              <button type="button" className="btn-mpesa-pay" disabled title="M-Pesa payments are not live yet">
                <Smartphone size={18} /><span>Pay with M-Pesa</span>
              </button>
              <p className="mpesa-disclaimer">M-Pesa checkout is being connected. You'll get an STK prompt on your phone once it's live.</p>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
