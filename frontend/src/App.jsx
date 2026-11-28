import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { ThemeProvider } from './contexts/ThemeContext';
import { AuthProvider, useAuth, homePathFor } from './contexts/AuthContext';
import DashboardLayout from './components/layout/DashboardLayout';
import { Loading } from './components/common';
import Login from './pages/auth/Login';
import Signup from './pages/auth/Signup';
import ForgotPassword from './pages/auth/ForgotPassword';

import BuyerOverview from './pages/buyer/Overview';
import BuyerCatalog from './pages/buyer/Catalog';
import BuyerRfqs from './pages/buyer/Rfqs';
import NewRfq from './pages/buyer/NewRfq';
import BuyerOrders from './pages/buyer/Orders';
import BuyerAccount from './pages/buyer/Account';

import SupplierOverview from './pages/supplier/Overview';
import SupplierCatalog from './pages/supplier/Catalog';
import SupplierDemand from './pages/supplier/Demand';
import SupplierOrders from './pages/supplier/Orders';
import SupplierAccount from './pages/supplier/Account';

import AdminOverview from './pages/admin/Overview';
import AdminUsers from './pages/admin/Users';
import AdminPools from './pages/admin/Pools';
import AdminOrders from './pages/admin/Orders';

const FullPageLoading = () => (
  <div style={{ display: 'flex', minHeight: '100vh', alignItems: 'center', justifyContent: 'center' }}>
    <Loading />
  </div>
);

/** Requires a session; optionally a specific role (other roles are sent to their own home). */
const RequireAuth = ({ role, children }) => {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <FullPageLoading />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (role && user.role !== role) return <Navigate to={homePathFor(user.role)} replace />;
  return children;
};

/** Login/signup pages bounce signed-in users to their workspace. */
const GuestOnly = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <FullPageLoading />;
  return user ? <Navigate to={homePathFor(user.role)} replace /> : children;
};

const Home = () => {
  const { user, loading } = useAuth();
  if (loading) return <FullPageLoading />;
  return <Navigate to={user ? homePathFor(user.role) : '/login'} replace />;
};

const roleRoutes = (role, routes) =>
  routes.map(({ path, element }) => (
    <Route key={path} path={path} element={<RequireAuth role={role}>{element}</RequireAuth>} />
  ));

function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/login" element={<GuestOnly><Login /></GuestOnly>} />
            <Route path="/signup" element={<GuestOnly><Signup /></GuestOnly>} />
            <Route path="/forgot-password" element={<GuestOnly><ForgotPassword /></GuestOnly>} />

            <Route element={<RequireAuth><DashboardLayout /></RequireAuth>}>
              {roleRoutes('MANUFACTURER', [
                { path: '/buyer/overview', element: <BuyerOverview /> },
                { path: '/buyer/catalog', element: <BuyerCatalog /> },
                { path: '/buyer/rfqs', element: <BuyerRfqs /> },
                { path: '/buyer/rfqs/new', element: <NewRfq /> },
                { path: '/buyer/orders', element: <BuyerOrders /> },
                { path: '/buyer/orders/:orderId', element: <BuyerOrders /> },
                { path: '/buyer/account', element: <BuyerAccount /> },
              ])}
              {roleRoutes('SUPPLIER', [
                { path: '/supplier/overview', element: <SupplierOverview /> },
                { path: '/supplier/catalog', element: <SupplierCatalog /> },
                { path: '/supplier/demand', element: <SupplierDemand /> },
                { path: '/supplier/orders', element: <SupplierOrders /> },
                { path: '/supplier/orders/:orderId', element: <SupplierOrders /> },
                { path: '/supplier/account', element: <SupplierAccount /> },
              ])}
              {roleRoutes('ADMIN', [
                { path: '/admin/overview', element: <AdminOverview /> },
                { path: '/admin/users', element: <AdminUsers /> },
                { path: '/admin/pools', element: <AdminPools /> },
                { path: '/admin/orders', element: <AdminOrders /> },
              ])}
            </Route>

            <Route path="*" element={<Home />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
