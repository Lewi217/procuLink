import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, AlertCircle } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { useAuth } from '../../contexts/AuthContext';
import { PageHeader, StatCard, PoolBar, StatusBadge, Loading, ErrorNotice, Empty, TrustScore } from '../../components/common';
import { kes, qty, shortRef, date, num } from '../../lib/format';
import './Buyer.css';

const OPEN_ORDER = ['AWAITING_PAYMENT', 'PAID', 'FULFILLED'];

export async function loadPoolsFor(rfqs) {
  const ids = [...new Set(rfqs.map((r) => r.poolId).filter(Boolean))];
  const pools = await Promise.all(ids.map((id) => api.get(`/pools/${id}`).then((r) => r.data).catch(() => null)));
  return Object.fromEntries(pools.filter(Boolean).map((p) => [p.id, p]));
}

export default function BuyerOverview() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { data, error, loading, reload } = useApi(async () => {
    const [rfqs, orders, trust] = await Promise.all([
      api.get('/rfq/mine', { status: 'PARSED,POOLING', pageSize: 50 }),
      api.get('/orders/mine', { pageSize: 50 }),
      api.get(`/trust-score/${user.id}`).catch(() => null),
    ]);
    return { rfqs: rfqs.data, orders: orders.data, pools: await loadPoolsFor(rfqs.data), trust: trust?.data };
  }, [user.id]);

  if (loading && !data) return <div className="buyer-page"><Loading /></div>;
  if (error && !data) return <div className="buyer-page"><ErrorNotice error={error} onRetry={reload} /></div>;

  const { rfqs, orders, pools, trust } = data;
  const openOrders = orders.filter((o) => OPEN_ORDER.includes(o.status));
  const toPay = orders.filter((o) => o.status === 'AWAITING_PAYMENT' && o.myContribution?.paymentStatus === 'PENDING');
  const saved = orders
    .filter((o) => o.status !== 'CANCELLED' && o.item && o.myContribution)
    .reduce((sum, o) => sum + (o.item.retailPricePerUnit - o.item.bulkPricePerUnit) * o.myContribution.quantity, 0);

  return (
    <div className="buyer-page">
      <PageHeader
        crumbs={[date(new Date().toISOString()), user.county || 'Kenya']}
        title="YOUR PROCUREMENT"
        subtitle="Buy together. Reach bulk prices faster."
        actions={<button className="btn-primary" onClick={() => navigate('/buyer/rfqs/new')}><Plus size={16} /> New RFQ</button>}
      />

      <div className="stats-row">
        <StatCard label="Active RFQs" value={String(rfqs.length).padStart(2, '0')} sub="POOLING" />
        <StatCard label="Open orders" value={String(openOrders.length).padStart(2, '0')} sub="IN PROGRESS" />
        <StatCard label="KES saved¹" value={num(Math.round(saved))} sub="VS RETAIL" accent />
      </div>

      {toPay.map((o) => (
        <div className="alert-banner" key={o.id}>
          <div className="alert-banner-left">
            <div className="alert-icon-circle"><AlertCircle size={18} /></div>
            <div>
              <div className="alert-title">Pool locked. Your bulk price is secured.</div>
              <div className="alert-subtext">{shortRef('ORD', o.id)} · {o.item?.name} · {kes(o.myContribution.amountDue)} due</div>
            </div>
          </div>
          <button className="alert-btn" onClick={() => navigate(`/buyer/orders/${o.id}`)}>View order →</button>
        </div>
      ))}

      <div className="section-header">
        <h2 className="section-title">ACTIVE RFQs</h2>
        <span className="section-count">{String(rfqs.length).padStart(2, '0')} REQUESTS</span>
      </div>

      {rfqs.length === 0 ? (
        <Empty title="No active requests" action={<button className="btn-primary" onClick={() => navigate('/buyer/rfqs/new')}><Plus size={16} /> Request material</button>}>
          Describe what you need and we'll pool it with other manufacturers to reach the bulk price.
        </Empty>
      ) : (
        <div className="rfq-cards-grid">
          {rfqs.map((r) => {
            const pool = pools[r.poolId];
            const remaining = pool ? Math.max(0, pool.thresholdQuantity - pool.totalQuantity) : null;
            return (
              <div key={r.id} className="rfq-card list-card clickable" onClick={() => navigate('/buyer/rfqs')}>
                <div className="rfq-card-header">
                  <span className="rfq-ref">{shortRef('RFQ', r.id)}</span>
                  <StatusBadge status={r.status} />
                </div>
                <h3 className="rfq-material">{r.parsed.material}</h3>
                <p className="rfq-meta">
                  Your request: {qty(r.parsed.quantity, r.parsed.unit)}
                  {pool?.bulkPricePerUnit ? ` · ${kes(pool.bulkPricePerUnit)}/${r.parsed.unit.toLowerCase()} bulk` : ''}
                </p>
                {pool && <PoolBar total={pool.totalQuantity} threshold={pool.thresholdQuantity} unit={pool.unit} />}
                {pool && (
                  <p className="rfq-hint">
                    {qty(remaining, pool.unit)} to bulk price · {pool.contributingManufacturerCount} buyer{pool.contributingManufacturerCount === 1 ? '' : 's'} · {pool.supplierName}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}

      <div className="section-header" style={{ marginTop: '1.75rem' }}>
        <h2 className="section-title">ORDER REGISTER</h2>
        <Link to="/buyer/orders" className="view-all">View all →</Link>
      </div>

      {orders.length === 0 ? (
        <Empty title="No orders yet">When a pool you're in reaches its threshold, it locks and becomes an order here.</Empty>
      ) : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr><th>ORDER</th><th>MATERIAL</th><th>YOUR QTY</th><th>YOUR TOTAL</th><th>STATUS</th><th /></tr>
            </thead>
            <tbody>
              {orders.slice(0, 5).map((o) => (
                <tr key={o.id}>
                  <td className="mono">{shortRef('ORD', o.id)}</td>
                  <td style={{ fontWeight: 500 }}>{o.item?.name}</td>
                  <td>{o.myContribution ? qty(o.myContribution.quantity, o.item?.unit) : '—'}</td>
                  <td style={{ fontWeight: 600 }}>{kes(o.myContribution?.amountDue)}</td>
                  <td><StatusBadge status={o.status} /></td>
                  <td><Link to={`/buyer/orders/${o.id}`} className="action-link">Track →</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="list-card" style={{ maxWidth: 420 }}>
        <TrustScore score={trust} />
        <span className="muted small">Confirm deliveries promptly to keep your score high — suppliers see it.</span>
      </div>

      <p className="footnote">¹ Retail minus bulk price on your share of every order that wasn't cancelled.</p>
    </div>
  );
}
