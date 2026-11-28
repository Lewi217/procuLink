import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, LogOut, Layers, Menu, User } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import ThemeToggle from '../ThemeToggle';
import './Layout.css';

const ROLE_LABEL = { MANUFACTURER: 'MANUFACTURER', SUPPLIER: 'SUPPLIER', ADMIN: 'ADMIN' };
const ACCOUNT_PATH = { MANUFACTURER: '/buyer/account', SUPPLIER: '/supplier/account' };

const initialsOf = (name = '') =>
  name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase() || 'PL';

const TopNav = ({ onMenu }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  const displayName = user?.businessName || user?.fullName || '';
  const today = new Date().toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).toUpperCase();

  const signOut = async () => {
    setOpen(false);
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <header className="topnav">
      <div style={{ display: 'flex', alignItems: 'center', height: '100%' }}>
        <button className="icon-btn menu-btn" onClick={onMenu} aria-label="Open menu"><Menu size={20} /></button>
        <div className="topnav-brand">
          <div className="brand-icon-box"><Layers size={18} /></div>
          <span className="brand-title">JUMUA</span>
        </div>

        <div className="topnav-user-selector" ref={ref}>
          <button
            type="button"
            style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}
            onClick={() => setOpen((o) => !o)}
            aria-expanded={open}
          >
            <span className="topnav-company topnav-company-text">{displayName}</span>
            <span className="role-pill">{ROLE_LABEL[user?.role] || user?.role}</span>
            <ChevronDown size={14} color="var(--text-muted)" />
          </button>

          {open && (
            <div className="role-dropdown-menu">
              <div style={{ padding: '0.5rem 0.75rem' }}>
                <div style={{ fontWeight: 600, fontSize: '0.875rem' }}>{user?.fullName}</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{user?.phoneNumber || user?.email}</div>
              </div>
              <div style={{ height: 1, background: 'var(--border-color)', margin: '0.25rem 0' }} />
              {ACCOUNT_PATH[user?.role] && (
                <button className="role-dropdown-item" onClick={() => { setOpen(false); navigate(ACCOUNT_PATH[user.role]); }}>
                  <span style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}><User size={14} /> Account settings</span>
                </button>
              )}
              <button className="role-dropdown-item" onClick={signOut}>
                <span style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}><LogOut size={14} /> Sign out</span>
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="topnav-right">
        <div className="topnav-location-time">{today} · {(user?.county || 'Kenya').toUpperCase()}</div>
        <ThemeToggle />
        <button title="Sign out" aria-label="Sign out" onClick={signOut} className="icon-btn"><LogOut size={18} /></button>
        <div className="user-avatar" title={displayName}>{initialsOf(displayName)}</div>
      </div>
    </header>
  );
};

export default TopNav;
