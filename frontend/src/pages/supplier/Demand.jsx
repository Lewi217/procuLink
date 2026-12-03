import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { useAuth } from '../../contexts/AuthContext';
import { PageHeader, StatCard, PoolBar, StatusBadge, Loading, ErrorNotice, Empty } from '../../components/common';
import { kes, qty, shortRef, dateTime, num } from '../../lib/format';
import '../buyer/Buyer.css';
import './Supplier.css';

const FILTERS = [['OPEN', 'Filling'], ['LOCKED', 'Locked'], ['FULFILLED', 'Fulfilled'], ['', 'All']];

export default function SupplierDemand() {
  const { user } = useAuth();
  const [status, setStatus] = useState('OPEN');
  const { data, error, loading, reload } = useApi(async () => {
    const [pools, orders] = await Promise.all([
      api.get('/pools', { supplierId: user.id, status, pageSize: 100 }),
      api.get('/orders/supplier', { pageSize: 100 }),
    ]);
    return { pools: pools.data, orderByPool: Object.fromEntries(orders.data.map((o) => [o.poolId, o])) };
  }, [user.id, status]);

  const pools = data?.pools || [];
  const pipeline = pools.reduce((s, p) => s + p.totalQuantity * (p.bulkPricePerUnit || 0), 0);
  const buyers = pools.reduce((s, p) => s + (p.contributingManufacturerCount || 0), 0);

  return (
    <div className="supplier-page">
      <PageHeader crumbs={['Supplier workspace', 'Demand']} title="Demand aggregation"
        subtitle="Pools fill as manufacturers request your materials. They lock automatically at your bulk threshold." />

      <div className="stats-row">
        <StatCard label="Pools shown" value={String(pools.length).padStart(2, '0')} sub={status ? status : 'ALL'} />
        <StatCard label="Contributing buyers" value={num(buyers)} sub="MANUFACTURERS" />
        <StatCard label="Pipeline value" value={kes(pipeline).replace('KES ', '')} sub="KES AT BULK PRICE" accent />
      </div>

      <div className="tabs">
        {FILTERS.map(([v, l]) => (
          <button key={l} className={`tab ${status === v ? 'active' : ''}`} onClick={() => setStatus(v)}>{l}</button>
        ))}
      </div>

      <ErrorNotice error={error} onRetry={reload} />
      {loading && !data ? <Loading /> : pools.length === 0 ? (
        <Empty title="No pools here">{status === 'OPEN' ? 'New pools open when manufacturers request your materials.' : 'Nothing with this status yet.'}</Empty>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {pools.map((p) => {
            const order = data.orderByPool[p.id];
            return (
              <div key={p.id} className="rfq-card" style={{ borderColor: p.status === 'LOCKED' ? 'rgba(249, 115, 22, 0.4)' : undefined }}>
                <div className="row-between" style={{ alignItems: 'flex-start' }}>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span className="rfq-ref">{shortRef('POOL', p.id)}</span>
                      <StatusBadge status={p.status === 'OPEN' ? 'POOLING' : p.status} />
                    </div>
                    <h3 className="rfq-material" style={{ marginTop: '0.25rem' }}>{p.catalogItemName}</h3>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: '1.25rem', fontWeight: 800, fontFamily: 'var(--font-mono)' }}>{kes(p.totalQuantity * p.bulkPricePerUnit)}</div>
                    <div className="muted small">{p.contributingManufacturerCount} buyer(s) participating</div>
                  </div>
                </div>
                <PoolBar total={p.totalQuantity} threshold={p.thresholdQuantity} unit={p.unit} />
                <div className="row-between">
                  <span className="muted small">Opened {dateTime(p.createdAt)} · {kes(p.bulkPricePerUnit)}/unit bulk · {qty(Math.max(0, p.thresholdQuantity - p.totalQuantity), p.unit)} to go</span>
                  {order && <Link className="btn-secondary btn-sm" to={`/supplier/orders/${order.id}`}>Order {shortRef('ORD', order.id)} →</Link>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
