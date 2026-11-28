import React, { useEffect, useId } from 'react';
import { AlertCircle, CheckCircle2, Info, Loader2, X } from 'lucide-react';
import { STATUS_LABEL, num, pct as pctOf, unitLabel } from '../lib/format';
import './common.css';

const BADGE_CLASS = {
  POOLING: 'badge-pooling', OPEN: 'badge-pooling', PARSED: 'badge-default',
  LOCKED: 'badge-locked', AWAITING_PAYMENT: 'badge-locked', PENDING: 'badge-locked',
  PAID: 'badge-info', COMPLETED: 'badge-fulfilled', FULFILLED: 'badge-info',
  DELIVERED: 'badge-fulfilled', CANCELLED: 'badge-danger', EXPIRED: 'badge-danger', FAILED: 'badge-danger',
  ACTIVE: 'badge-fulfilled', SUSPENDED: 'badge-danger',
};

export const StatusBadge = ({ status, label }) => (
  <span className={`badge ${BADGE_CLASS[status] || 'badge-default'}`}>{label || STATUS_LABEL[status] || status}</span>
);

export const PageHeader = ({ crumbs = [], title, subtitle, actions }) => (
  <div className="page-header">
    {crumbs.length > 0 && (
      <div className="breadcrumb">
        {crumbs.map((c, i) => (
          <React.Fragment key={i}>
            {i > 0 && <span className="sep">/</span>}
            <span>{c}</span>
          </React.Fragment>
        ))}
      </div>
    )}
    <div className="page-title-row">
      <h1 className="page-title">{title}</h1>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
    {subtitle && <p className="page-subtitle">{subtitle}</p>}
  </div>
);

export const StatCard = ({ label, value, sub, accent }) => (
  <div className={`stat-card ${accent ? 'stat-card--accent' : ''}`}>
    <span className="stat-label">{label}</span>
    <div className="stat-value-row">
      <span className={`stat-value ${accent ? 'accent' : ''}`}>{value}</span>
      {sub && <span className="stat-sub">{sub}</span>}
    </div>
  </div>
);

export const PoolBar = ({ total, threshold, unit, suffix = 'pooled' }) => {
  const p = pctOf(total, threshold);
  return (
    <div className="pool-bar-container">
      <div className="pool-bar-label">
        <span>{num(total)} / {num(threshold)} {unitLabel(unit)} {suffix}</span>
        <span className="pool-pct">{p}%</span>
      </div>
      <div className="pool-bar" role="progressbar" aria-valuenow={p} aria-valuemin={0} aria-valuemax={100}>
        <div className="pool-bar-fill" style={{ width: `${p}%` }} />
      </div>
    </div>
  );
};

export const Notice = ({ type = 'info', title, children, onClose, action }) => {
  const Icon = type === 'success' ? CheckCircle2 : type === 'error' ? AlertCircle : Info;
  return (
    <div className={`notice notice-${type}`} role={type === 'error' ? 'alert' : 'status'}>
      <Icon size={18} className="notice-icon" />
      <div className="notice-body">
        {title && <div className="notice-title">{title}</div>}
        {children && <div className="notice-text">{children}</div>}
      </div>
      {action}
      {onClose && (
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Dismiss"><X size={16} /></button>
      )}
    </div>
  );
};

export const ErrorNotice = ({ error, onRetry }) =>
  error ? (
    <Notice type="error" title="Couldn't load this" action={onRetry && <button className="btn-secondary btn-sm" onClick={onRetry}>Retry</button>}>
      {error.message}
    </Notice>
  ) : null;

export const Loading = ({ label = 'Loading…' }) => (
  <div className="loading-row"><Loader2 size={18} className="spin" /> {label}</div>
);

export const Empty = ({ title, children, action }) => (
  <div className="empty-state">
    <div className="empty-title">{title}</div>
    {children && <p>{children}</p>}
    {action}
  </div>
);

export const Modal = ({ title, subtitle, onClose, children, width = 520 }) => {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose?.();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div className="modal-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div className="catalog-modal" style={{ maxWidth: width }} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <div>
            {subtitle && <span className="rfq-ref">{subtitle}</span>}
            <h3 className="modal-title">{title}</h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
};

/** Label + control + error/hint. Links the label to its (single) child control for accessibility. */
export const Field = ({ label, error, hint, children }) => {
  const autoId = useId();
  const child = React.Children.only(children);
  const id = child.props.id || autoId;
  return (
    <div className={`field-group ${error ? 'has-error' : ''}`}>
      {label && <label htmlFor={id}>{label}</label>}
      {React.cloneElement(child, { id, 'aria-invalid': !!error || undefined })}
      {error ? <span className="field-error" role="alert">{error}</span> : hint ? <span className="field-hint">{hint}</span> : null}
    </div>
  );
};

export const TrustScore = ({ score }) => {
  if (!score) return null;
  return (
    <div className="trust-score">
      <div className="trust-score-value">{score.score ?? '—'}</div>
      <div>
        <div className="trust-score-label">Trust score</div>
        <div className="trust-score-meta">
          {score.score === null || score.score === undefined
            ? 'No completed orders yet'
            : `${score.fulfilledOrders} fulfilled · ${score.cancelledOrders} cancelled`}
        </div>
      </div>
    </div>
  );
};

/** Map an ApiError's fields (camelCase keys) to a {field: message} object for forms. */
export const fieldErrors = (err) => (err?.fields && typeof err.fields === 'object' ? err.fields : {});
