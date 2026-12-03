import React, { useState } from 'react';
import { Plus, Search, Pencil, Trash2 } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { useAuth } from '../../contexts/AuthContext';
import { PageHeader, Loading, ErrorNotice, Empty, Modal, Field, Notice, fieldErrors } from '../../components/common';
import { CATEGORIES, UNITS, kes, qty, unitLabel } from '../../lib/format';
import '../buyer/Buyer.css';
import './Supplier.css';

const EMPTY = {
  name: '', category: 'METAL', unit: 'KG', retailPricePerUnit: '', bulkPricePerUnit: '',
  bulkThresholdQuantity: '', stockQuantity: '',
};

export default function SupplierCatalog() {
  const { user, reloadMe } = useAuth();
  const [search, setSearch] = useState('');
  const [editing, setEditing] = useState(null); // EMPTY for new, item for edit
  const [deleting, setDeleting] = useState(null);
  const [flash, setFlash] = useState(null);

  const { data, error, loading, reload } = useApi(
    () => api.get(`/catalog/supplier/${user.id}`, { pageSize: 100 }).then((r) => r.data), [user.id],
  );

  const items = (data || []).filter((i) => i.name.toLowerCase().includes(search.toLowerCase()) || i.category.toLowerCase().includes(search.toLowerCase()));

  const done = (msg) => { setEditing(null); setDeleting(null); setFlash(msg); reload(); reloadMe().catch(() => {}); };

  return (
    <div className="supplier-page">
      <PageHeader crumbs={['Supplier workspace', 'Catalog']} title="Material catalog"
        subtitle="Publish materials, manage stock and set the quantity that unlocks your bulk price."
        actions={<button className="btn-primary" onClick={() => setEditing(EMPTY)}><Plus size={16} /> Add material</button>} />

      {flash && <Notice type="success" onClose={() => setFlash(null)}>{flash}</Notice>}

      <div className="toolbar">
        <div className="grow"><Search size={16} />
          <input className="input-styled" placeholder="Filter your materials…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
      </div>

      <ErrorNotice error={error} onRetry={reload} />
      {loading && !data ? <Loading /> : data && (
        items.length === 0 ? (
          <Empty title={data.length ? 'No matches' : 'No materials yet'} action={!data.length && <button className="btn-primary" onClick={() => setEditing(EMPTY)}><Plus size={16} /> Add material</button>}>
            {data.length ? 'Try another search.' : 'Add the raw materials you sell. Manufacturers pool orders against them.'}
          </Empty>
        ) : (
          <div className="table-wrapper">
            <table className="data-table">
              <thead><tr><th>MATERIAL</th><th>CATEGORY</th><th>STOCK</th><th>RETAIL</th><th>BULK</th><th>BULK THRESHOLD</th><th>ACTIONS</th></tr></thead>
              <tbody>
                {items.map((i) => (
                  <tr key={i.id}>
                    <td style={{ fontWeight: 600 }}>{i.name}</td>
                    <td><span className="badge badge-default">{i.category}</span></td>
                    <td>{qty(i.stockQuantity, i.unit)}</td>
                    <td className="muted">{kes(i.retailPricePerUnit)}/{unitLabel(i.unit, 1)}</td>
                    <td style={{ fontWeight: 700, color: 'var(--primary)' }}>{kes(i.bulkPricePerUnit)}/{unitLabel(i.unit, 1)}</td>
                    <td>{qty(i.bulkThresholdQuantity, i.unit)}</td>
                    <td>
                      <div style={{ display: 'flex', gap: '0.25rem' }}>
                        <button className="icon-btn" title="Edit" aria-label={`Edit ${i.name}`} onClick={() => setEditing(i)}><Pencil size={15} /></button>
                        <button className="icon-btn" title="Remove" aria-label={`Remove ${i.name}`} onClick={() => setDeleting(i)}><Trash2 size={15} /></button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
      <p className="footnote">Changing a bulk threshold applies to new pools. Pools already filling keep their threshold.</p>

      {editing && <ItemModal item={editing} onClose={() => setEditing(null)} onSaved={(isNew) => done(isNew ? 'Material published to the catalog.' : 'Material updated.')} />}
      {deleting && (
        <Modal title={`Remove ${deleting.name}?`} onClose={() => setDeleting(null)} width={440}>
          <DeleteBody item={deleting} onCancel={() => setDeleting(null)} onDone={() => done('Material removed from the catalog.')} />
        </Modal>
      )}
    </div>
  );
}

function ItemModal({ item, onClose, onSaved }) {
  const isNew = !item.id;
  const [form, setForm] = useState(() => ({ ...EMPTY, ...Object.fromEntries(Object.entries(item).map(([k, v]) => [k, v ?? ''])) }));
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const errs = fieldErrors(error);

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const body = {
      name: form.name.trim(), category: form.category, unit: form.unit,
      retailPricePerUnit: Number(form.retailPricePerUnit), bulkPricePerUnit: Number(form.bulkPricePerUnit),
      bulkThresholdQuantity: Number(form.bulkThresholdQuantity), stockQuantity: Number(form.stockQuantity || 0),
    };
    try {
      if (isNew) await api.post('/catalog', body);
      else await api.put(`/catalog/${item.id}`, body);
      onSaved(isNew);
    } catch (err) {
      setError(err);
      setSaving(false);
    }
  };

  const saving_pct = form.retailPricePerUnit && form.bulkPricePerUnit
    ? Math.round((1 - form.bulkPricePerUnit / form.retailPricePerUnit) * 100) : null;

  return (
    <Modal title={isNew ? 'Add material' : `Edit ${item.name}`} onClose={onClose}>
      <form onSubmit={save} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {error && <Notice type="error">{error.message}</Notice>}
        <Field label="Material name" error={errs.name}>
          <input required minLength={2} className="input-styled" placeholder="e.g. Mild steel flat bar, 40x6mm" value={form.name} onChange={set('name')} />
        </Field>
        <div className="form-grid-2">
          <Field label="Category" error={errs.category}>
            <select className="input-styled" value={form.category} onChange={set('category')}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select>
          </Field>
          <Field label="Unit of measure" error={errs.unit}>
            <select className="input-styled" value={form.unit} onChange={set('unit')}>{UNITS.map((u) => <option key={u}>{u}</option>)}</select>
          </Field>
          <Field label="Retail price (KES / unit)" error={errs.retailPricePerUnit}>
            <input type="number" min="0.01" step="0.01" required className="input-styled" value={form.retailPricePerUnit} onChange={set('retailPricePerUnit')} />
          </Field>
          <Field label="Bulk price (KES / unit)" error={errs.bulkPricePerUnit || errs.body} hint={saving_pct !== null && saving_pct >= 0 ? `${saving_pct}% off retail` : undefined}>
            <input type="number" min="0.01" step="0.01" required className="input-styled" value={form.bulkPricePerUnit} onChange={set('bulkPricePerUnit')} />
          </Field>
          <Field label="Bulk threshold (units)" error={errs.bulkThresholdQuantity} hint="Pool locks at this total">
            <input type="number" min="1" required className="input-styled" value={form.bulkThresholdQuantity} onChange={set('bulkThresholdQuantity')} />
          </Field>
          <Field label="Stock available" error={errs.stockQuantity}>
            <input type="number" min="0" className="input-styled" value={form.stockQuantity} onChange={set('stockQuantity')} />
          </Field>
        </div>
        <button type="submit" className="btn-primary" style={{ justifyContent: 'center' }} disabled={saving}>
          {saving ? 'Saving…' : isNew ? 'Publish material' : 'Save changes'}
        </button>
      </form>
    </Modal>
  );
}

function DeleteBody({ item, onCancel, onDone }) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const remove = async () => {
    setBusy(true);
    try { await api.del(`/catalog/${item.id}`); onDone(); } catch (err) { setError(err); setBusy(false); }
  };
  return (
    <>
      {error && <Notice type="error">{error.message}</Notice>}
      <p className="muted">It will no longer appear in search or accept new RFQs. Existing pools and orders are not affected.</p>
      <div className="page-actions" style={{ justifyContent: 'flex-end' }}>
        <button className="btn-secondary" onClick={onCancel}>Keep it</button>
        <button className="btn-danger" onClick={remove} disabled={busy}>{busy ? 'Removing…' : 'Remove material'}</button>
      </div>
    </>
  );
}
