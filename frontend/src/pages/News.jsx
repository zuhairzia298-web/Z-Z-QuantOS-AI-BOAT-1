import { useState } from 'react';
import { useFetch, post } from '../api.js';
import { Panel, Badge, Loading, Meter } from '../components/ui.jsx';

export default function News() {
  const { data: news, loading } = useFetch('/news?limit=60');
  const { data: sources } = useFetch('/news/sources');
  const [filter, setFilter] = useState('all');
  const [form, setForm] = useState({ name: '', type: 'rss', priority: 2 });

  const filtered = news?.filter((n) => filter === 'all' || n.category === filter);

  const addSource = async () => {
    if (!form.name) return;
    await post('/news/sources', { name: form.name, type: form.type, priority: parseInt(form.priority, 10) });
    setForm({ name: '', type: 'rss', priority: 2 });
  };

  return (
    <div>
      <div className="page-head">
        <div className="section-title">News Intelligence Terminal</div>
        <div style={{ display: 'flex', gap: 8 }}>
          {['all', 'macro', 'crypto', 'central-banks', 'energy', 'precious-metals', 'equities', 'bonds'].map((c) => (
            <button key={c} className={`btn btn-sm ${filter === c ? 'btn-primary' : ''}`} onClick={() => setFilter(c)}>{c}</button>
          ))}
        </div>
      </div>

      <div className="grid grid-3">
        <Panel title="AI News Feed" sub="FinBERT + FinLLM · RAG indexed" style={{ gridColumn: 'span 2' }}>
          {loading ? <Loading /> : (filtered || []).slice(0, 15).map((n) => (
            <div key={n.id} className="list-item">
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center' }}>
                <span style={{ fontWeight: 500 }}>{n.title}</span>
                <Badge type={n.sentiment > 0.1 ? 'buy' : n.sentiment < -0.1 ? 'sell' : 'neutral'}>{n.sentiment.toFixed(2)}</Badge>
              </div>
              <div className="muted" style={{ fontSize: 10.5, marginTop: 3, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <span>{n.source}</span>
                <span>{new Date(n.time).toLocaleString()}</span>
                <span>Impact <b>{n.marketImpact}</b></span>
                <span>Trust <b>{n.trustScore}</b></span>
                <span>Confidence <b>{n.confidence}</b></span>
                <span>{n.crossVerified ? '✔ Verified' : 'Unverified'}</span>
              </div>
              <div style={{ display: 'flex', gap: 4, marginTop: 4, flexWrap: 'wrap' }}>
                {n.entities?.map((e) => <span key={e} className="badge info">{e}</span>)}
                {(n.keywords || []).slice(0, 4).map((k) => <span key={k} className="badge neutral" style={{ opacity: 0.6 }}>{k}</span>)}
              </div>
            </div>
          ))}
        </Panel>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Panel title="Source Reliability">
            {(sources || []).slice(0, 8).map((s) => (
              <div key={s.id} className="list-item" style={{ padding: '6px 0' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ fontSize: 11.5 }}>{s.name}</span>
                  <Badge type={s.reliability > 0.9 ? 'buy' : s.reliability > 0.7 ? 'info' : 'warning'}>{s.reliability}</Badge>
                </div>
                <div className="muted" style={{ fontSize: 10 }}>{s.type} · Priority {s.priority} · {s.enabled ? 'Enabled' : 'Disabled'}</div>
              </div>
            ))}
          </Panel>
          <Panel title="Manual Source Manager" sub="Add websites, RSS, Telegram, APIs">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <input placeholder="Source name (e.g. My RSS Feed)" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              <div style={{ display: 'flex', gap: 8 }}>
                <select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })} style={{ flex: 1 }}>
                  {['rss', 'website', 'telegram', 'whatsapp', 'x', 'discord', 'reddit', 'api'].map((t) => <option key={t}>{t}</option>)}
                </select>
                <select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                  {[1, 2, 3, 4].map((p) => <option key={p} value={p}>P{p}</option>)}
                </select>
              </div>
              <button className="btn btn-primary" onClick={addSource}>Add Source</button>
            </div>
          </Panel>
          <Panel title="Sentiment Distribution">
            {(() => {
              const cats = {};
              (news || []).forEach((n) => { cats[n.sentiment > 0.1 ? 'Bullish' : n.sentiment < -0.1 ? 'Bearish' : 'Neutral'] = (cats[n.sentiment > 0.1 ? 'Bullish' : n.sentiment < -0.1 ? 'Bearish' : 'Neutral'] || 0) + 1; });
              const total = (news || []).length || 1;
              return Object.entries(cats).map(([k, v]) => (
                <Meter key={k} label={k} value={v} pct={(v / total) * 100} color={k === 'Bullish' ? 'var(--green)' : k === 'Bearish' ? 'var(--red)' : 'var(--amber)'} />
              ));
            })()}
          </Panel>
        </div>
      </div>
    </div>
  );
}
