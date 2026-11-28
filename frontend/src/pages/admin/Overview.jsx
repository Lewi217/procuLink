import React from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { PageHeader, StatCard, Loading, ErrorNotice, StatusBadge, PoolBar, Empty } from '../../components/common';
import { kes, num, shortRef } from '../../lib/format';
import '../buyer/Buyer.css';

export default function AdminOverview() {
  const { data, error, loading, reload } = useApi(async () => {
    const [stats, pools, orders] = await Promise.all([
      api.get('/admin/dashboard/stats'),
      api.get('/admin/pools', { status: 'OPEN', pageSize: 6 }),
      api.get('/admin/orders', { status: 'AWAITING_PAYMENT,PAID,FULFILLED', pageSize: 6 }),
    ]);
    return { stats: stats.data, pools: pools.data, orders: orders.data };
  }, []);

  if (loading && !data) return <div className="buyer-page"><Loading /></div>;
  if (error && !data) return <div className="buyer-page"><ErrorNotice error={error} onRetry={reload} /></div>;
  const { stats, pools, orders } = data;
  const nearlyFull = [...pools].sort((a, b) => b.percentComplete - a.percentComplete);

  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Admin console']} title="PLATFORM DASHBOARD" subtitle="Users, demand and order flow across ProcuLink." />
      <div className="stats-row" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        <StatCard label="Total users" value={num(stats.totalUsers)} sub="ALL ROLES" />
        <StatCard label="Active pools" value={num(stats.activePools)} sub="FILLING" />
        <StatCard label="Orders this month" value={num(stats.ordersThisMonth)} sub="EXCL. CANCELLED" />
        <StatCard label="GMV this month" value={kes(stats.gmvThisMonth).replace('KES ', '')} sub="KES" accent />
      </div>

      <div className="two-col-layout">
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div className="section-header"><h2 className="section-title">POOLS CLOSEST TO LOCKING</h2><Link className="view-all" to="/admin/pools">Manage →</Link></div>
          {nearlyFull.length === 0 ? <Empty title="No open pools" /> : nearlyFull.map((p) => (
            <div key={p.id} className="list-card">
              <div className="row-between"><span className="strong">{p.catalogItemName}</span><span className="muted small">{p.supplierName}</span></div>
              <PoolBar total={p.totalQuantity} threshold={p.thresholdQuantity} unit={p.unit} />
            </div>
          ))}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div className="section-header"><h2 className="section-title">ORDERS IN FLIGHT</h2><Link className="view-all" to="/admin/orders">Manage →</Link></div>
          {orders.length === 0 ? <Empty title="No active orders" /> : orders.map((o) => (
            <div key={o.id} className="list-card">
              <div className="row-between"><span className="rfq-ref">{shortRef('ORD', o.id)}</span><StatusBadge status={o.status} /></div>
              <div className="row-between"><span className="strong">{o.item?.name}</span><span>{kes(o.totalAmount)}</span></div>
              <span className="muted small">{o.supplierName} · {o.contributions?.length} buyers</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
