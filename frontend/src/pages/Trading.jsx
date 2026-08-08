import { useState } from 'react';
import { useFetch, post } from '../api.js';
import { Panel, Badge, Loading, StatCard } from '../components/ui.jsx';

export default function Trading() {
  const { data: positions, refresh: refreshPos } = useFetch('/trading/positions');
  const { data: orders } = useFetch('/trading/orders?limit=15');
  const { data: mt5 } = useFetch('/mt5/status');
  const { data: mt5Symbols } = useFetch('/mt5/symbols');
  const { data: history } = useFetch('/mt5/history');
  const [mode, setMode] = useState('manual');
  const [form, setForm] = useState({ symbol: 'EURUSD', side: 'buy', volume: 0.1, stopLoss: '', takeProfit: '' });
  const [result, setResult] = useState(null);

  const placeOrder = async () => {
    const res = await post('/trading/orders', {
      symbol: form.symbol,
      side: form.side,
      volume: parseFloat(form.volume) || 0.1,
      stopLoss: form.stopLoss ? parseFloat(form.stopLoss) : null,
      takeProfit: form.takeProfit ? parseFloat(form.takeProfit) : null,
      comment: 'web-terminal'
    });
    setResult(res);
    refreshPos();
  };

  const closePos = async (id) => {
    await post(`/trading/positions/${id}/close`, { reason: 'manual' });
    refreshPos();
  };

  const toggleMode = async (m) => {
    const res = await post('/trading/mode', { mode: m });
    setMode(res.mode);
  };

  return (
    <div>
      <div className="page-head">
        <div className="section-title">Trading Engine & MT5 Integration</div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <span className="pill">Mode: <b className={mode === 'auto' ? 'green' : 'amber'}>{mode}</b></span>
          <button className={`btn btn-sm ${mode === 'manual' ? 'btn-primary' : ''}`} onClick={() => toggleMode('manual')}>Manual</button>
          <button className={`btn btn-sm ${mode === 'auto' ? 'btn-primary' : ''}`} onClick={() => toggleMode('auto')}>Auto Trade</button>
        </div>
      </div>

      <div className="grid grid-4">
        <StatCard label="MT5 Status" value={mt5?.connected ? 'Connected' : 'Offline'} color={mt5?.connected ? 'green' : 'red'} sub={`Mode: ${mt5?.mode} · Latency ${mt5?.latency}ms`} />
        <StatCard label="Account" value={mt5?.account?.login || '—'} sub={mt5?.account?.broker} />
        <StatCard label="Balance" value={mt5?.account ? `$${mt5.account.balance?.toLocaleString()}` : '—'} color="green" />
        <StatCard label="Equity" value={mt5?.account ? `$${mt5.account.equity?.toLocaleString()}` : '—'} color="blue" />
      </div>

      <div style={{ height: 16 }} />
      <div className="grid grid-3">
        <Panel title="MT5 Connection" sub="How to trade your real account">
          <div className="kv" style={{ marginBottom: 8 }}>
            <dt>Mode</dt><dd><Badge type={mt5?.mode === 'live' ? 'buy' : 'neutral'}>{mt5?.mode || 'demo'}</Badge></dd>
            <dt>Bridge</dt><dd className="muted">{mt5?.bridge ? <a className="green" href={mt5.bridge} target="_blank" rel="noreferrer">{mt5.bridge}</a> : '—'}</dd>
            <dt>Connected</dt><dd className={mt5?.connected ? 'green' : 'red'}>{mt5?.connected ? 'Yes' : 'No'}</dd>
            <dt>Broker</dt><dd className="muted">{mt5?.account?.broker || mt5?.account?.server || '—'}</dd>
          </div>
          <div className="muted" style={{ fontSize: 11, lineHeight: 1.6 }}>
            {mt5?.mode === 'live'
              ? 'Live bridge active. Orders below are sent to your MT5 terminal. See docs/MT5_CONNECTION.md.'
              : (
                <>
                  <b>To connect a real MT5 account:</b>
                  <ol style={{ margin: '6px 0 0 16px', padding: 0 }}>
                    <li>Run <code>bridge/mt5_bridge.py</code> on a Windows PC/VPS with your MT5 terminal logged in.</li>
                    <li>Set <code>MT5_ENABLED=live</code> and <code>MT5_BRIDGE_URL=http://&lt;ip&gt;:5001</code>.</li>
                    <li>Restart the backend — this panel will show <span className="green">Connected</span>.</li>
                  </ol>
                  Full guide: <code>docs/MT5_CONNECTION.md</code>
                </>
              )}
          </div>
        </Panel>

        <Panel title="New Order" sub="Market execution terminal">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div>
              <label className="muted" style={{ fontSize: 11 }}>Symbol</label>
              <select value={form.symbol} onChange={(e) => setForm({ ...form, symbol: e.target.value })} style={{ width: '100%' }}>
                {(mt5Symbols || []).map((s) => <option key={s.symbol} value={s.symbol}>{s.symbol} · {s.bid}/{s.ask}</option>)}
              </select>
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <button className={`btn ${form.side === 'buy' ? 'btn-primary' : ''}`} style={{ flex: 1 }} onClick={() => setForm({ ...form, side: 'buy' })}>BUY</button>
              <button className={`btn btn-danger ${form.side === 'sell' ? '' : 'btn-danger'}`} style={{ flex: 1 }} onClick={() => setForm({ ...form, side: 'sell' })}>SELL</button>
            </div>
            <div>
              <label className="muted" style={{ fontSize: 11 }}>Volume (lots)</label>
              <input type="number" step="0.01" value={form.volume} onChange={(e) => setForm({ ...form, volume: e.target.value })} style={{ width: '100%' }} />
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <input placeholder="Stop Loss" value={form.stopLoss} onChange={(e) => setForm({ ...form, stopLoss: e.target.value })} style={{ flex: 1 }} />
              <input placeholder="Take Profit" value={form.takeProfit} onChange={(e) => setForm({ ...form, takeProfit: e.target.value })} style={{ flex: 1 }} />
            </div>
            <button className="btn btn-primary" onClick={placeOrder}>Place Order</button>
            {result && (
              <div className={`list-item ${result.status === 'rejected' ? 'red' : 'green'}`} style={{ padding: 8, borderRadius: 8 }}>
                <b>{result.status.toUpperCase()}</b> {result.violations ? `: ${result.violations.join(', ')}` : ` — ${form.side} ${form.volume} ${form.symbol}`}
              </div>
            )}
          </div>
        </Panel>

        <Panel title="Open Positions" sub="Live P&L monitor" style={{ gridColumn: 'span 2' }}>
          {positions?.length ? (
            <table>
              <thead><tr><th>Symbol</th><th>Side</th><th>Volume</th><th>Entry</th><th>SL</th><th>TP</th><th>Profit</th><th>Source</th><th></th></tr></thead>
              <tbody>
                {positions.map((p) => (
                  <tr key={p.id}>
                    <td style={{ fontWeight: 700 }}>{p.symbol}</td>
                    <td><Badge type={p.side}>{p.side}</Badge></td>
                    <td>{p.volume}</td>
                    <td>{p.entryPrice}</td>
                    <td className="red">{p.stopLoss ?? '—'}</td>
                    <td className="green">{p.takeProfit ?? '—'}</td>
                    <td className={p.profit >= 0 ? 'green' : 'red'} style={{ fontWeight: 700 }}>${p.profit}</td>
                    <td className="muted">{p.source}</td>
                    <td><button className="btn btn-sm btn-danger" onClick={() => closePos(p.id)}>Close</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <div className="empty">No open positions</div>}
        </Panel>
      </div>

      <div style={{ height: 16 }} />
      <div className="grid grid-2">
        <Panel title="Recent Orders" sub="Order execution log">
          <table>
            <thead><tr><th>Time</th><th>Symbol</th><th>Side</th><th>Volume</th><th>Price</th><th>Status</th><th>Reason</th></tr></thead>
            <tbody>
              {(orders || []).slice(0, 10).map((o) => (
                <tr key={o.id}>
                  <td className="muted">{new Date(o.timestamp).toLocaleTimeString()}</td>
                  <td style={{ fontWeight: 600 }}>{o.symbol}</td>
                  <td><Badge type={o.side}>{o.side}</Badge></td>
                  <td>{o.volume}</td>
                  <td>{o.price}</td>
                  <td><Badge type={o.status === 'filled' ? 'buy' : o.status === 'rejected' ? 'sell' : 'neutral'}>{o.status}</Badge></td>
                  <td>
                    {o.status === 'rejected'
                      ? <span className="muted" style={{ fontSize: 11 }} title={o.rejectReason}>{o.rejectReason || '—'}</span>
                      : <span className="muted" style={{ fontSize: 11 }}>—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
        <Panel title="Trade History" sub="Closed positions (MT5)">
          <table>
            <thead><tr><th>Symbol</th><th>Side</th><th>Entry</th><th>Exit</th><th>Profit</th><th>Reason</th></tr></thead>
            <tbody>
              {(history || []).slice(0, 10).map((h) => (
                <tr key={h.id}>
                  <td style={{ fontWeight: 600 }}>{h.symbol}</td>
                  <td><Badge type={h.side}>{h.side}</Badge></td>
                  <td>{h.entryPrice}</td>
                  <td>{h.exitPrice}</td>
                  <td className={h.profit >= 0 ? 'green' : 'red'} style={{ fontWeight: 700 }}>${h.profit}</td>
                  <td className="muted">{h.closeReason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>
    </div>
  );
}
