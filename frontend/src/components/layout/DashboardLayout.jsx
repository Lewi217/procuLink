import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import Sidebar from './Sidebar';
import TopNav from './TopNav';
import './Layout.css';

const DashboardLayout = () => {
  const { user } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <div className="layout-container">
      <TopNav onMenu={() => setMenuOpen(true)} />
      <div className="layout-main-row">
        <Sidebar role={user?.role} open={menuOpen} onNavigate={() => setMenuOpen(false)} />
        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export default DashboardLayout;
