import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { PageHeader, Loading, ErrorNotice, Empty, PoolBar } from '../../components/common';
import { CATEGORIES, COUNTIES, kes, unitLabel, qty } from '../../lib/format';
import './Buyer.css';

export default function BuyerCatalog() {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [county, setCounty] = useState('');
  const [page, setPage] = useState(1);

  const { data, error, loading, reload } = useApi(async () => {
    const [items, pools] = await Promise.all([
      api.get('/catalog', { search: query, category, county, page, pageSize: 12 }),
      api.get('/pools', { status: 'OPEN', pageSize: 100 }),
    ]);
    return {
      items: items.data, meta: items.meta,
      pools: Object.fromEntries(pools.data.map((p) => [p.catalogItemId, p])),
    };
  }, [query, category, county, page]);

  const applySearch = (e) => { e.preventDefault(); setPage(1); setQuery(search.trim()); };

  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Manufacturer workspace', 'Catalog']} title="BROWSE MATERIALS"
        subtitle="Compare retail and pooled bulk prices from verified suppliers." />

      <form className="toolbar" onSubmit={applySearch}>
        <div className="grow">
          <Search size={16} />
          <input className="input-styled" placeholder="Search e.g. steel sheets, timber, cement…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input-styled" value={category} onChange={(e) => { setPage(1); setCategory(e.target.value); }} aria-label="Category">
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c[0] + c.slice(1).toLowerCase()}</option>)}
        </select>
        <select className="input-styled" value={county} onChange={(e) => { setPage(1); setCounty(e.target.value); }} aria-label="County">
          <option value="">All counties</option>
          {COUNTIES.map((c) => <option key={c}>{c}</option>)}
        </select>
        <button className="btn-secondary" type="submit">Search</button>
      </form>

      <ErrorNotice error={error} onRetry={reload} />
      {loading && !data ? <Loading /> : data && (
        data.items.length === 0 ? (
          <Empty title="No materials found">Try a different search, category or county.</Empty>
        ) : (
          <>
            <div className="rfq-cards-grid">
              {data.items.map((item) => {
                const pool = data.pools[item.id];
                const savePct = Math.round((1 - item.bulkPricePerUnit / item.retailPricePerUnit) * 100);
                return (
                  <div key={item.id} className="rfq-card list-card">
                    <div className="rfq-card-header">
                      <span className="rfq-ref">{item.category}</span>
                      <span className="badge badge-fulfilled">SAVE {savePct}%</span>
                    </div>
                    <h3 className="rfq-material">{item.name}</h3>
                    <p className="rfq-meta">{item.supplierName} · {item.supplierCounty}</p>
                    <div className="row-between">
                      <div>
                        <div className="muted small">Retail</div>
                        <div style={{ textDecoration: 'line-through', color: 'var(--text-muted)' }}>{kes(item.retailPricePerUnit)}/{unitLabel(item.unit, 1)}</div>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        <div className="muted small">Pooled bulk price</div>
                        <div style={{ fontWeight: 800, color: 'var(--primary)', fontSize: '1.125rem' }}>{kes(item.bulkPricePerUnit)}/{unitLabel(item.unit, 1)}</div>
                      </div>
                    </div>
                    {pool ? (
                      <PoolBar total={pool.totalQuantity} threshold={pool.thresholdQuantity} unit={pool.unit} suffix="pooled so far" />
                    ) : (
                      <p className="rfq-hint">No open pool yet — be the first. Bulk price unlocks at {qty(item.bulkThresholdQuantity, item.unit)}.</p>
                    )}
                    <button className="btn-primary" style={{ justifyContent: 'center' }} onClick={() => navigate(`/buyer/rfqs/new?item=${item.id}`)}>
                      {pool ? 'Join this pool →' : 'Request this material →'}
                    </button>
                  </div>
                );
              })}
            </div>
            {data.meta.totalPages > 1 && (
              <div className="pagination">
                <button className="btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>← Prev</button>
                <span>Page {page} of {data.meta.totalPages}</span>
                <button className="btn-secondary btn-sm" disabled={page >= data.meta.totalPages} onClick={() => setPage(page + 1)}>Next →</button>
              </div>
            )}
          </>
        )
      )}
    </div>
  );
}
