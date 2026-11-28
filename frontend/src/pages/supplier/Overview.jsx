import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ListFilter } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { useAuth } from '../../contexts/AuthContext';
import { PageHeader, StatCard, PoolBar, StatusBadge, Loading, ErrorNotice, Empty, TrustScore } from '../../components/common';
import { kes, qty, shortRef, date, unitLabel } from '../../lib/format';
import '../buyer/Buyer.css';
import './Supplier.css';

export default function SupplierOverview() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { data, error, loading, reload } = useApi(async () => {
    const [catalog, pools, orders, trust] = await Promise.all([
      api.get(`/catalog/supplier/${user.id}`, { pageSize: 100 }),
      api.get('/pools', { supplierId: user.id, status: 'OPEN', pageSize: 50 }),
      api.get('/orders/supplier', { pageSize: 50 }),
      api.get(`/trust-score/${user.id}`).catch(() => null),
    ]);
    return { catalog: catalog.data, pools: pools.data, orders: orders.data, trust: trust?.data };
  }, [user.id]);

  if (loading && !data) return <div className="supplier-page"><Loading /></div>;
  if (error && !data) return <div className="supplier-page"><ErrorNotice error={error} onRetry={reload} /></div>;
  const { catalog, pools, orders, trust } = data;
  const active = orders.filter((o) => ['AWAITING_PAYMENT', 'PAID', 'FULFILLED'].includes(o.status));
  const toDispatch = orders.filter((o) => o.status === 'PAID');

  return (
    <div className="supplier-page">
      <PageHeader crumbs={[date(new Date().toISOString()), user.county || 'Kenya']} title="SUPPLY OPERATIONS"
        subtitle="Monitor pooled demand. Keep your stock moving."
        actions={<button className="btn-secondary" onClick={() => navigate('/supplier/catalog')}><ListFilter size={16} /> Manage catalog</button>} />

      <div className="stats-row">
        <StatCard label="Filling pools" value={String(pools.length).padStart(2, '0')} sub="ACCEPTING RFQS" />
        <StatCard label="Live materials" value={String(catalog.length).padStart(2, '0')} sub="IN CATALOG" />
        <StatCard label="Active orders" value={String(active.length).padStart(2, '0')} sub={toDispatch.length ? `${toDispatch.length} READY TO DISPATCH` : 'IN PROGRESS'} accent />
      </div>

      <div className="section-header">
        <h2 className="section-title">MATERIAL CATALOG</h2>
        <Link to="/supplier/catalog" className="view-all">Manage →</Link>
      </div>
      {catalog.length === 0 ? (
        <Empty title="Your catalog is empty" action={<Link className="btn-primary" to="/supplier/catalog">Add your first material →</Link>}>
          Manufacturers can only pool orders for materials you list.
        </Empty>
      ) : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead><tr><th>MATERIAL</th><th>CATEGORY</th><th>STOCK</th><th>RETAIL</th><th>BULK</th><th>BULK MIN.</th></tr></thead>
            <tbody>
              {catalog.slice(0, 6).map((i) => (
                <tr key={i.id}>
                  <td style={{ fontWeight: 600 }}>{i.name}</td>
                  <td><span className="badge badge-default">{i.category}</span></td>
                  <td>{qty(i.stockQuantity, i.unit)}</td>
                  <td className="muted">{kes(i.retailPricePerUnit)}/{unitLabel(i.unit, 1)}</td>
                  <td style={{ fontWeight: 700, color: 'var(--primary)' }}>{kes(i.bulkPricePerUnit)}/{unitLabel(i.unit, 1)}</td>
                  <td>{qty(i.bulkThresholdQuantity, i.unit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="demand-pool-grid">
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div className="section-header" style={{ marginTop: 0 }}>
            <h2 className="section-title">INCOMING DEMAND</h2>
            <Link to="/supplier/demand" className="view-all">{String(pools.length).padStart(2, '0')} POOLS →</Link>
          </div>
          {pools.length === 0 ? <Empty title="No open pools">Pools open as soon as a manufacturer requests one of your materials.</Empty> : (
            <div className="incoming-demand-cards">
              {pools.slice(0, 4).map((p) => (
                <div key={p.id} className="rfq-card">
                  <div className="rfq-card-header"><span className="rfq-ref">{shortRef('POOL', p.id)}</span><StatusBadge status="POOLING" /></div>
                  <h3 className="rfq-material">{p.catalogItemName}</h3>
                  <PoolBar total={p.totalQuantity} threshold={p.thresholdQuantity} unit={p.unit} />
                  <p className="rfq-hint">{p.contributingManufacturerCount} buyer(s) · {kes(p.totalQuantity * p.bulkPricePerUnit)} so far</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div className="section-header" style={{ marginTop: 0 }}>
            <h2 className="section-title">ORDERS</h2>
            <Link to="/supplier/orders" className="view-all">All →</Link>
          </div>
          {active.length === 0 ? <Empty title="No active orders" /> : active.slice(0, 3).map((o) => (
            <div key={o.id} className="locked-pool-card" style={{ cursor: 'pointer' }} onClick={() => navigate(`/supplier/orders/${o.id}`)}>
              <div className="locked-pool-card-header"><span className="rfq-ref">{shortRef('ORD', o.id)}</span><StatusBadge status={o.status} /></div>
              <div className="locked-pool-title">{o.item?.name} · {qty(o.totalQuantity, o.item?.unit)}</div>
              <div className="locked-pool-price-row">
                <span className="locked-pool-price">{kes(o.totalAmount)}</span>
                <span className="locked-pool-buyers">{o.contributions?.length} buyers</span>
              </div>
            </div>
          ))}
          <div className="list-card"><TrustScore score={trust} /></div>
        </div>
      </div>
    </div>
  );
}
