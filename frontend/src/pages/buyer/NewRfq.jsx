import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Layers, Sparkles, Search, Check } from 'lucide-react';
import { api } from '../../api/client';
import { Notice, PoolBar, Field, fieldErrors } from '../../components/common';
import { kes, qty, unitLabel, num } from '../../lib/format';
import './Buyer.css';

const EXAMPLES = [
  'Nahitaji mabati 20 ya 3mm kwa job ya gate',
  'I need 150 kg of flat bars 40x6 delivered to Industrial Area',
  'Saruji magunia 10',
  'Hardwood timber 2x4, 60 meters',
];

const newId = () =>
  (crypto.randomUUID ? crypto.randomUUID() : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
  }));

export default function NewRfq() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const presetItemId = params.get('item');

  const [step, setStep] = useState(presetItemId ? 2 : 1);
  const [rawText, setRawText] = useState('');
  const [parsing, setParsing] = useState(false);
  const [parseResult, setParseResult] = useState(null);
  const [parseError, setParseError] = useState(null);

  const [item, setItem] = useState(null);
  const [quantity, setQuantity] = useState('');
  const [notes, setNotes] = useState('');
  const [pool, setPool] = useState(null);

  const [pickerOpen, setPickerOpen] = useState(false);
  const [pickerQuery, setPickerQuery] = useState('');
  const [pickerItems, setPickerItems] = useState([]);

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [result, setResult] = useState(null);
  const [clientGeneratedId] = useState(newId);

  // Preselected from the catalog page
  useEffect(() => {
    if (!presetItemId) return;
    api.get(`/catalog/${presetItemId}`).then((r) => {
      setItem(r.data);
      setRawText(`Request for ${r.data.name}`);
    }).catch((e) => setParseError(e));
  }, [presetItemId]);

  // Current open pool for the selected item
  useEffect(() => {
    if (!item) { setPool(null); return; }
    let live = true;
    api.get('/pools', { catalogItemId: item.id, status: 'OPEN', pageSize: 1 })
      .then((r) => live && setPool(r.data[0] || null))
      .catch(() => live && setPool(null));
    return () => { live = false; };
  }, [item]);

  // Manual catalog picker search
  useEffect(() => {
    if (!pickerOpen) return;
    const t = setTimeout(() => {
      api.get('/catalog', { search: pickerQuery, pageSize: 20 }).then((r) => setPickerItems(r.data)).catch(() => setPickerItems([]));
    }, 250);
    return () => clearTimeout(t);
  }, [pickerOpen, pickerQuery]);

  const handleParse = async () => {
    if (rawText.trim().length < 3) return;
    setParsing(true);
    setParseError(null);
    setParseResult(null);
    try {
      const res = await api.post('/rfq/parse', { rawText, inputChannel: 'APP_TEXT' });
      const p = res.data.parsed;
      setParseResult(res.data);
      const matched = await api.get(`/catalog/${p.matchedCatalogItemId}`);
      setItem(matched.data);
      setQuantity(p.quantity ? String(p.quantity) : '');
      setNotes(p.notes || '');
      setStep(2);
    } catch (err) {
      setParseError(err);
      if (err.code === 'PARSE_FAILED') {
        setPickerOpen(true);
        setStep(2);
      }
    } finally {
      setParsing(false);
    }
  };

  const chooseItem = async (id) => {
    const r = await api.get(`/catalog/${id}`);
    setItem(r.data);
    setPickerOpen(false);
  };

  const q = Number(quantity) || 0;
  const projected = pool ? pool.totalQuantity + q : q;
  const threshold = pool ? pool.thresholdQuantity : item?.bulkThresholdQuantity;
  const willLock = item && q > 0 && projected >= threshold;
  const alternatives = useMemo(() => parseResult?.alternativeMatches || [], [parseResult]);

  const submit = async () => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const res = await api.post('/rfq', {
        rawText: rawText.trim() || `Request for ${item.name}`,
        inputChannel: 'APP_TEXT',
        matchedCatalogItemId: item.id,
        quantity: q,
        unit: item.unit,
        notes: notes.trim() || null,
        parseConfidence: parseResult?.parseConfidence ?? null,
        clientGeneratedId,
      });
      setResult(res.data);
    } catch (err) {
      setSubmitError(err);
    } finally {
      setSubmitting(false);
    }
  };

  if (result) {
    const locked = result.status === 'LOCKED';
    return (
      <div className="buyer-page">
        <Notice type="success" title={locked ? 'Pool locked — bulk price secured!' : 'RFQ submitted and pooled'}>
          {locked
            ? `Your ${qty(result.parsed.quantity, result.parsed.unit)} pushed the pool over its threshold. An order has been created at the bulk price.`
            : `Your ${qty(result.parsed.quantity, result.parsed.unit)} of ${result.parsed.material} joined the pool. You'll pay only when the pool locks.`}
        </Notice>
        <div className="page-actions">
          <button className="btn-primary" onClick={() => navigate(locked ? '/buyer/orders' : '/buyer/rfqs')}>
            {locked ? 'View order →' : 'View my RFQs →'}
          </button>
          <button className="btn-secondary" onClick={() => navigate('/buyer/overview')}>Back to overview</button>
        </div>
      </div>
    );
  }

  return (
    <div className="buyer-page">
      <div className="page-header">
        <Link to="/buyer/rfqs" className="back-link">
          <ArrowLeft size={14} /><span>MY RFQS</span><span className="sep">/</span>
          <span style={{ color: 'var(--text-main)', fontWeight: 600 }}>NEW RFQ</span>
        </Link>
        <h1 className="page-title" style={{ marginTop: '0.5rem' }}>REQUEST MATERIAL</h1>
        <p className="page-subtitle">Tell us what you need in English or Swahili. We'll match it to a supplier pool.</p>
      </div>

      <div className="describe-stepper-bar">
        <div className="stepper-tab-left">
          <button type="button" className={`step-btn ${step === 1 ? 'active' : 'completed'}`} onClick={() => setStep(1)}>01 / DESCRIBE</button>
          <div className="stepper-tab-divider" />
          <button type="button" className={`step-btn ${step === 2 ? 'active' : ''}`} disabled={!item && !pickerOpen} onClick={() => setStep(2)}>02 / REVIEW</button>
        </div>
        <span className="stepper-help-text">Review your details before joining a pool.</span>
      </div>

      {step === 1 && (
        <div className="prompt-card">
          <label className="input-title-label" htmlFor="rfq-text">What material do you need?</label>
          <div className="textarea-wrapper">
            <textarea id="rfq-text" className="prompt-textarea" value={rawText} maxLength={500}
              onChange={(e) => setRawText(e.target.value)}
              placeholder="e.g. Nahitaji mabati 20 ya 3mm, ama: I need 200 kg of mild steel flat bars 40 x 6 mm" />
            <span className="char-counter">{rawText.length} / 500</span>
          </div>
          <div className="toolbar" style={{ gap: '0.4rem' }}>
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" className="badge badge-default" style={{ cursor: 'pointer', textTransform: 'none', fontSize: '0.75rem', padding: '0.3rem 0.6rem' }} onClick={() => setRawText(ex)}>
                {ex}
              </button>
            ))}
          </div>
          {parseError && parseError.code !== 'PARSE_FAILED' && <Notice type="error">{parseError.message}</Notice>}
          <div className="row-between">
            <span className="input-subhint">Include material, size, quantity and where to deliver.</span>
            <div className="page-actions">
              <button type="button" className="btn-secondary" onClick={() => { setPickerOpen(true); setStep(2); }}>Pick from catalog instead</button>
              <button type="button" className="btn-primary" onClick={handleParse} disabled={parsing || rawText.trim().length < 3}>
                <Sparkles size={15} /> {parsing ? 'Reading your request…' : 'Find matching pool'}
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 2 && (
        <>
          {parseError?.code === 'PARSE_FAILED' && (
            <Notice type="warning" title="We couldn't match that automatically">Pick the material from the catalog below.</Notice>
          )}
          <div className="two-col-layout">
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {(pickerOpen || !item) && (
                <div className="parsed-card">
                  <div className="parsed-card-header"><span className="parsed-card-title">CHOOSE MATERIAL</span></div>
                  <div className="toolbar"><div className="grow"><Search size={16} />
                    <input className="input-styled" autoFocus placeholder="Search the catalog…" value={pickerQuery} onChange={(e) => setPickerQuery(e.target.value)} />
                  </div></div>
                  <div className="option-list" style={{ maxHeight: 320, overflowY: 'auto' }}>
                    {pickerItems.map((i) => (
                      <button key={i.id} type="button" className={`option ${item?.id === i.id ? 'selected' : ''}`} onClick={() => chooseItem(i.id)}>
                        <span><span className="strong">{i.name}</span><br /><span className="muted small">{i.supplierName}</span></span>
                        <span className="small" style={{ color: 'var(--primary)', fontWeight: 700 }}>{kes(i.bulkPricePerUnit)}/{unitLabel(i.unit, 1)}</span>
                      </button>
                    ))}
                    {pickerItems.length === 0 && <span className="muted">No matches.</span>}
                  </div>
                </div>
              )}

              {item && (
                <div className="matching-pool-box">
                  <div className="matching-pool-header">
                    <div className="matching-pool-title"><Layers size={16} color="var(--primary)" />
                      <span>{pool ? 'Matching pool found' : 'You will open a new pool'}</span>
                    </div>
                    <span className="matching-pool-supplier">{item.supplierName}</span>
                  </div>
                  <div className="matching-pool-price-row">
                    <div className="matching-pool-price">{kes(item.bulkPricePerUnit * q)}</div>
                    <span className="matching-unit-price">{kes(item.bulkPricePerUnit)} / {unitLabel(item.unit, 1)} bulk · retail {kes(item.retailPricePerUnit)}</span>
                  </div>
                  <PoolBar total={Math.min(projected, threshold)} threshold={threshold} unit={item.unit} suffix="after your request" />
                  <p className="pool-lock-hint">
                    {willLock
                      ? `Your ${qty(q, item.unit)} completes this pool — it will lock immediately and create your order at the bulk price.`
                      : `${pool ? `${num(pool.totalQuantity)} already pooled by ${pool.contributingManufacturerCount} buyer(s). ` : ''}Bulk price locks at ${qty(threshold, item.unit)}. You save ${kes((item.retailPricePerUnit - item.bulkPricePerUnit) * q)} vs retail.`}
                  </p>
                </div>
              )}

              {alternatives.length > 0 && !pickerOpen && (
                <div className="parsed-card">
                  <div className="parsed-card-header"><span className="parsed-card-title">NOT QUITE RIGHT?</span></div>
                  <div className="option-list">
                    {alternatives.map((a) => (
                      <button key={a.catalogItemId} type="button" className={`option ${item?.id === a.catalogItemId ? 'selected' : ''}`} onClick={() => chooseItem(a.catalogItemId)}>
                        <span>{a.catalogItemName}</span><span className="muted small">{Math.round(a.confidence * 100)}% match</span>
                      </button>
                    ))}
                    <button type="button" className="btn-text-action" onClick={() => setPickerOpen(true)}><Search size={14} /> Search the full catalog</button>
                  </div>
                </div>
              )}
            </div>

            <div className="parsed-card">
              <div className="parsed-card-header">
                <span className="parsed-card-title">YOUR REQUEST</span>
                {parseResult && <span className="badge-reviewed">{Math.round(parseResult.parseConfidence * 100)}% MATCH</span>}
              </div>
              <div className="parsed-fields-list">
                <div className="parsed-field-item">
                  <span className="parsed-field-label">Material</span>
                  <span className="parsed-field-value">{item ? item.name : '—'}</span>
                </div>
                {item && !pickerOpen && (
                  <button type="button" className="edit-details-link" style={{ alignSelf: 'flex-start' }} onClick={() => setPickerOpen(true)}>Change material →</button>
                )}
                {parseResult?.parsed?.material && item && parseResult.parsed.material !== item.name && (
                  <div className="parsed-field-item">
                    <span className="parsed-field-label">You asked for</span>
                    <span className="parsed-field-value">{parseResult.parsed.material}</span>
                  </div>
                )}
                <div className="qty-unit-row">
                  <Field label="Quantity" error={fieldErrors(submitError).quantity}>
                    <input type="number" min={1} className="input-styled" value={quantity} onChange={(e) => setQuantity(e.target.value)} placeholder="0" />
                  </Field>
                  <Field label="Unit">
                    <input className="input-styled" value={item ? unitLabel(item.unit) : ''} disabled />
                  </Field>
                </div>
                <Field label="Notes for the supplier" hint="Gauge, size, delivery location, deadline…">
                  <textarea className="input-styled" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} />
                </Field>
                {rawText && (
                  <div className="parsed-field-item">
                    <span className="parsed-field-label">Original text</span>
                    <span className="parsed-field-value" style={{ fontWeight: 400, fontStyle: 'italic' }}>"{rawText}"</span>
                  </div>
                )}
              </div>
            </div>
          </div>

          {submitError && <Notice type="error" title="Couldn't submit">{submitError.message}</Notice>}

          <div className="rfq-bottom-bar">
            <p className="bottom-bar-hint">No payment now. You pay only when the pool reaches its threshold and your order is locked.</p>
            <div className="bottom-bar-actions">
              <button type="button" className="btn-secondary" onClick={() => setStep(1)}>← Edit description</button>
              <button type="button" className="btn-primary" onClick={submit} disabled={submitting || !item || q < 1}>
                <Check size={16} /> {submitting ? 'Submitting…' : 'Submit RFQ'}
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
