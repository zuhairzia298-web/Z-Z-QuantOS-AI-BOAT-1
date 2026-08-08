import { useEffect, useState } from 'react';
import { get, post } from '../api.js';
import { Panel, Badge, Loading, StatCard } from '../components/ui.jsx';

const MASK = '******';
const MASK_SENTINEL = '***';

const PROVIDERS = [
  { provider: 'whatsapp', name: 'WhatsApp', icon: '◈' },
  { provider: 'telegram', name: 'Telegram', icon: '✈' },
  { provider: 'mt5', name: 'MetaTrader 5', icon: '⇄' }
];

export default function Connections() {
  const [statuses, setStatuses] = useState(null);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({
    whatsapp: { api_token: '', phone_number_id: '', webhook_secret: '' },
    telegram: { api_token: '' }
  });
  const [toast, setToast] = useState(null);

  useEffect(() => {
    get('/v1/integrations/connections')
      .then((res) => {
        const list = res.connections || [];
        setStatuses(list);
        const byProvider = Object.fromEntries(list.map((c) => [c.provider, c]));
        setForm((prev) => ({
          ...prev,
          whatsapp: {
            ...prev.whatsapp,
            api_token: byProvider.whatsapp?.configured ? MASK : ''
          },
          telegram: {
            ...prev.telegram,
            api_token: byProvider.telegram?.configured ? MASK : ''
          }
        }));
      })
      .catch((err) => showToast('error', `Failed to load connections: ${err.message}`))
      .finally(() => setLoading(false));
  }, []);

  function showToast(type, message) {
    setToast({ type, message });
    window.clearTimeout(showToast._t);
    showToast._t = window.setTimeout(() => setToast(null), 5000);
  }

  function setField(provider, field, value) {
    setForm((prev) => ({ ...prev, [provider]: { ...prev[provider], [field]: value } }));
  }

  function payload(provider) {
    const body = {};
    for (const [field, value] of Object.entries(form[provider])) {
      if (!value) continue;
      body[field] = value === MASK ? MASK_SENTINEL : value;
    }
    return body;
  }

  async function handleSave() {
    const sends = [];
    for (const { provider } of PROVIDERS) {
      const body = payload(provider);
      if (Object.keys(body).length) {
        sends.push(post(`/v1/integrations/connections?provider=${provider}`, body));
      }
    }
    if (!sends.length) {
      showToast('error', 'Nothing to save — fill at least one field.');
      return;
    }
    try {
      const results = await Promise.all(sends);
      const names = results.map((r) => r.provider).join(', ');
      showToast('success', `Saved connection(s): ${names}`);
    } catch (err) {
      showToast('error', `Save failed: ${err.message}`);
    }
  }

  async function handleTest() {
    const tests = PROVIDERS.map(({ provider }) =>
      post('/v1/integrations/connections/test', { provider })
        .then((r) => ({ provider, ok: r.result?.success, detail: r.result?.detail }))
        .catch((err) => ({ provider, ok: false, detail: err.message }))
    );
    const results = await Promise.all(tests);
    const lines = results.map((r) => `${r.provider}: ${r.ok ? 'OK' : 'FAIL'} — ${r.detail || 'n/a'}`);
    const allOk = results.every((r) => r.ok);
    showToast(allOk ? 'success' : 'error', lines.join(' · '));
  }

  const statusOf = (provider) => (statuses || []).find((c) => c.provider === provider);

  return (
    <div>
      <div className="page-head">
        <div className="section-title">Connections &amp; Integrations</div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button className="btn" onClick={handleTest}>Test Connection</button>
          <button className="btn btn-primary" onClick={handleSave}>Save Connections</button>
        </div>
      </div>

      <div className="grid grid-4">
        {PROVIDERS.map(({ provider, name, icon }) => {
          const s = statusOf(provider);
          return (
            <StatCard
              key={provider}
              label={name}
              icon={icon}
              value={<Badge type={s?.configured ? 'buy' : 'neutral'}>{s?.configured ? 'Configured' : 'Not configured'}</Badge>}
              sub={s ? `Type: ${s.type}${s.isActive ? ' · Active' : ''}` : '…'}
            />
          );
        })}
        <StatCard label="Status" value={loading ? 'Loading' : `${(statuses || []).length} provider(s)`} sub="WhatsApp · Telegram · MT5" />
      </div>

      <div style={{ height: 16 }} />
      <div className="grid grid-2">
        <Panel title="Telegram" sub="Telegram Bot Token">
          <Field
            label="Bot Token"
            type="password"
            value={form.telegram.api_token}
            placeholder={statusOf('telegram')?.configured ? MASK : '123456:ABC-DEF…'}
            onChange={(v) => setField('telegram', 'api_token', v)}
            note={statusOf('telegram')?.configured ? 'Leave as-is to keep the existing token.' : undefined}
          />
        </Panel>

        <Panel title="WhatsApp" sub="Meta Cloud API credentials">
          <Field
            label="API Token"
            type="password"
            value={form.whatsapp.api_token}
            placeholder={statusOf('whatsapp')?.configured ? MASK : 'EAAG…'}
            onChange={(v) => setField('whatsapp', 'api_token', v)}
            note={statusOf('whatsapp')?.configured ? 'Leave as-is to keep the existing token.' : undefined}
          />
          <Field
            label="Phone Number ID"
            value={form.whatsapp.phone_number_id}
            placeholder="123456789012345"
            onChange={(v) => setField('whatsapp', 'phone_number_id', v)}
          />
          <Field
            label="Webhook Verify Token"
            type="password"
            value={form.whatsapp.webhook_secret}
            placeholder="verify-token"
            onChange={(v) => setField('whatsapp', 'webhook_secret', v)}
          />
        </Panel>
      </div>

      {toast && (
        <div
          style={{
            position: 'fixed',
            right: 20,
            bottom: 20,
            zIndex: 100,
            maxWidth: 480,
            padding: '10px 14px',
            borderRadius: 8,
            fontSize: 12,
            background: 'var(--bg3)',
            border: `1px solid ${toast.type === 'success' ? 'var(--green)' : 'var(--red)'}`,
            color: toast.type === 'success' ? 'var(--green)' : 'var(--red)',
            boxShadow: '0 4px 16px rgba(0,0,0,0.4)'
          }}
        >
          {toast.message}
        </div>
      )}
    </div>
  );
}

function Field({ label, value, onChange, type = 'text', placeholder = '', note }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <label style={{ display: 'block', fontSize: 11, color: 'var(--muted)', marginBottom: 4 }}>{label}</label>
      <input
        type={type}
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        style={{ width: '100%' }}
        autoComplete="off"
      />
      {note && <div style={{ fontSize: 10, color: 'var(--muted)', marginTop: 3 }}>{note}</div>}
    </div>
  );
}
