import React, { useState } from 'react';
import { Search } from 'lucide-react';
import { api } from '../../api/client';
import { useApi } from '../../hooks/useApi';
import { useAuth } from '../../contexts/AuthContext';
import { PageHeader, Loading, ErrorNotice, Empty, StatusBadge, Notice } from '../../components/common';
import { date } from '../../lib/format';
import '../buyer/Buyer.css';

export default function AdminUsers() {
  const { user: me } = useAuth();
  const [role, setRole] = useState('');
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);

  const { data, error: loadError, loading, reload } = useApi(
    () => api.get('/admin/users', { role, status, search: query, page, pageSize: 20 }), [role, status, query, page],
  );

  const toggle = async (u) => {
    setBusy(u.id);
    setError(null);
    try {
      await api.put(`/admin/users/${u.id}/status`, { status: u.isActive ? 'SUSPENDED' : 'ACTIVE' });
      await reload();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="buyer-page">
      <PageHeader crumbs={['Admin console', 'Users']} title="USERS" subtitle="Manufacturers, suppliers and admins. Suspend accounts to block sign-in." />
      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); setPage(1); setQuery(search.trim()); }}>
        <div className="grow"><Search size={16} />
          <input className="input-styled" placeholder="Search name, business, phone or email" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input-styled" value={role} onChange={(e) => { setPage(1); setRole(e.target.value); }} aria-label="Role">
          <option value="">All roles</option><option value="MANUFACTURER">Manufacturers</option><option value="SUPPLIER">Suppliers</option><option value="ADMIN">Admins</option>
        </select>
        <select className="input-styled" value={status} onChange={(e) => { setPage(1); setStatus(e.target.value); }} aria-label="Status">
          <option value="">Any status</option><option value="ACTIVE">Active</option><option value="SUSPENDED">Suspended</option>
        </select>
        <button className="btn-secondary" type="submit">Search</button>
      </form>
      {error && <Notice type="error" onClose={() => setError(null)}>{error.message}</Notice>}
      <ErrorNotice error={loadError} onRetry={reload} />
      {loading && !data ? <Loading /> : data && (data.data.length === 0 ? <Empty title="No users match" /> : (
        <>
          <div className="table-wrapper">
            <table className="data-table">
              <thead><tr><th>NAME</th><th>BUSINESS</th><th>PHONE</th><th>ROLE</th><th>COUNTY</th><th>JOINED</th><th>STATUS</th><th /></tr></thead>
              <tbody>
                {data.data.map((u) => (
                  <tr key={u.id}>
                    <td style={{ fontWeight: 600 }}>{u.fullName}</td>
                    <td>{u.businessName || '—'}</td>
                    <td className="mono">{u.phoneNumber || u.email}</td>
                    <td><span className="badge badge-default">{u.role}</span>{u.accountType === 'SMS_ONLY' && <span className="muted small"> · SMS</span>}</td>
                    <td>{u.county || '—'}</td>
                    <td>{date(u.createdAt)}</td>
                    <td><StatusBadge status={u.isActive ? 'ACTIVE' : 'SUSPENDED'} label={u.isActive ? 'Active' : 'Suspended'} /></td>
                    <td>
                      {u.id !== me.id && (
                        <button className={u.isActive ? 'btn-danger btn-sm' : 'btn-secondary btn-sm'} disabled={busy === u.id} onClick={() => toggle(u)}>
                          {busy === u.id ? '…' : u.isActive ? 'Suspend' : 'Reactivate'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pagination">
            <span>{data.meta.totalItems} users</span>
            <button className="btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>← Prev</button>
            <span>Page {page} of {Math.max(1, data.meta.totalPages)}</span>
            <button className="btn-secondary btn-sm" disabled={page >= data.meta.totalPages} onClick={() => setPage(page + 1)}>Next →</button>
          </div>
        </>
      ))}
    </div>
  );
}
