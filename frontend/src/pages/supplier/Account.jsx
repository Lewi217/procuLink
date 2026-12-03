import React from 'react';
import { PageHeader } from '../../components/common';
import { ProfileForm } from '../buyer/Account';
import '../buyer/Buyer.css';
import './Supplier.css';

export default function SupplierAccount() {
  return (
    <div className="supplier-page">
      <PageHeader crumbs={['Supplier workspace', 'Account']} title="Supplier profile"
        subtitle="Business details buyers see, and your trust score." />
      <ProfileForm />
    </div>
  );
}
