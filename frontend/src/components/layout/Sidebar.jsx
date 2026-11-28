import React from 'react';
import { NavLink } from 'react-router-dom';
import { LayoutGrid, FileText, Box, User, List, Search, Layers, Users, ClipboardList } from 'lucide-react';
import './Layout.css';

const LINKS = {
  MANUFACTURER: {
    title: 'MANUFACTURER WORKSPACE',
    links: [
      { to: '/buyer/overview', icon: LayoutGrid, label: 'Overview' },
      { to: '/buyer/catalog', icon: Search, label: 'Browse catalog' },
      { to: '/buyer/rfqs', icon: FileText, label: 'My RFQs' },
      { to: '/buyer/orders', icon: Box, label: 'Orders' },
      { to: '/buyer/account', icon: User, label: 'Account' },
    ],
  },
  SUPPLIER: {
    title: 'SUPPLIER WORKSPACE',
    links: [
      { to: '/supplier/overview', icon: LayoutGrid, label: 'Overview' },
      { to: '/supplier/catalog', icon: List, label: 'Catalog' },
      { to: '/supplier/demand', icon: Layers, label: 'Demand pools' },
      { to: '/supplier/orders', icon: Box, label: 'Orders' },
      { to: '/supplier/account', icon: User, label: 'Account' },
    ],
  },
  ADMIN: {
    title: 'ADMIN CONSOLE',
    links: [
      { to: '/admin/overview', icon: LayoutGrid, label: 'Dashboard' },
      { to: '/admin/users', icon: Users, label: 'Users' },
      { to: '/admin/pools', icon: Layers, label: 'Pools' },
      { to: '/admin/orders', icon: ClipboardList, label: 'Orders' },
    ],
  },
};

const Sidebar = ({ role, open, onNavigate }) => {
  const cfg = LINKS[role] || LINKS.MANUFACTURER;
  return (
    <>
      <div className={`sidebar-backdrop ${open ? 'open' : ''}`} onClick={onNavigate} />
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="sidebar-section">
          <div className="sidebar-section-title">{cfg.title}</div>
          <nav className="sidebar-nav">
            {cfg.links.map(({ to, icon: Icon, label }) => (
              <NavLink key={to} to={to} onClick={onNavigate}
                className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}>
                <span className="sidebar-link-icon"><Icon size={18} /></span>
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
        <div className="sidebar-footer">
          <a className="sidebar-footer-link" href="mailto:support@proculink.co.ke">Help &amp; support ↗</a>
          <div className="sidebar-tagline">BUY TOGETHER.<br />BUILD MORE.</div>
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
