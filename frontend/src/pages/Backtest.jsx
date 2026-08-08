import { useState } from 'react';
import { useFetch, post } from '../api.js';
import { Panel, Badge, Loading, StatCard, Sparkline } from '../components/ui.jsx';

const STRATEGIES = ['trend-follow', 'rsi-mean-reversion', 'bollinger-reversion', 'macd-cross', 'breakout-donchian', 'smc-liquidity'];

export default function Backtest() {
  const [params, setParams] = useState({ symbol: 'EURUSD', strategy: 'trend-follow', timeframe: 'H1', candles: 500, riskPerTrade: 0.02 });
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  const { data: compare, refresh: refreshCompare } = useFetch('/backtest/compare?symbol=EURUSD&timeframe=H1');

  const run = async () => {
    setRunning(true);
    try {
      const res = await post('/backtest/run', { ...params, candles: parseInt(params.candles, 10), riskPerTrade: parseFloat(params.riskPerTrade) });
      setResult(res);
      refreshCompare();
    } finally {
      setRunning(false);
    }
  };

  return (
    <div>
      <div className="page-head">
        <div className="section-title">Backtesting Lab</div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <select value={params.symbol} onChange={(e) => setParams({ ...params, symbol: e.target.value })}>
            {['EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD', 'BTCUSD', 'US500', 'WTI'].map((s) => <option key={s}>{s}</option>)}
          </select>
          <select value={params.strategy} onChange={(e) => setParams({ ...params, strategy: e.target.value })}>
            {STRATEGIES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select value={params.timeframe} onChange={(e) => setParams({ ...params, timeframe: e.target.value })}>
            {['M15', 'M30', 'H1', 'H4', 'D1'].map((t) => <option key={t}>{t}</option>)}
          </select>
          <select value={params.candles} onChange={(e) => setParams({ ...params, candles: e.target.value })}>
            {[300, 500, 1000].map((c) => <option key={c} value={c}>{c} bars</option>)}
          </select>
          <button className="btn btn-primary" onClick={run} disabled={running}>{running ? 'Running...' : 'Run Backtest'}</button>
        </div>
      </div>

      {result && (
        <>
          <div className="grid grid-4">
            <StatCard label="Net Profit" value={`$${result.netProfit}`} color={result.netProfit >= 0 ? 'green' : 'red'} sub={`${result.returnPct}% return`} />
            <StatCard label="Win Rate" value={`${result.winRate}%`} color="blue" />
            <StatCard label="Profit Factor" value={result.profitFactor} color="purple" />
            <StatCard label="Max Drawdown" value={`${result.maxDrawdown}%`} color="red" />
          </div>
          <div style={{ height: 16 }} />
          <div className="grid grid-3">
            <Panel title="Equity Curve" sub={`${params.strategy} on ${params.symbol} ${params.timeframe}`} style={{ gridColumn: 'span 2' }}>
              <Sparkline data={(result.equityCurve || []).map((e) => e.value)} color="var(--accent)" height={180} />
              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 8 }} className="muted">
                <span>Start: ${result.initialCapital.toLocaleString()}</span>
                <span>Final: ${result.finalCapital.toLocaleString()}</span>
                <span>Trades: {result.totalTrades}</span>
              </div>
            </Panel>
            <Panel title="Summary">
              <div className="kv">
                <dt>Strategy</dt><dd>{result.strategy}</dd>
                <dt>Symbol</dt><dd>{result.symbol}</dd>
                <dt>Timeframe</dt><dd>{result.timeframe}</dd>
                <dt>Avg Trade</dt><dd>${result.avgTrade}</dd>
                <dt>Profit Factor</dt><dd>{result.profitFactor}</dd>
                <dt>Max DD</dt><dd className="red">{result.maxDrawdown}%</dd>
              </div>
            </Panel>
          </div>

          <div style={{ height: 16 }} />
          <Panel title="Trade List" sub="Last 15 trades">
            <table>
              <thead><tr><th>Side</th><th>Entry</th><th>Exit</th><th>Volume</th><th>Profit</th><th>Reason</th></tr></thead>
              <tbody>
                {(result.trades || []).slice(-15).map((t, i) => (
                  <tr key={i}>
                    <td><Badge type={t.side}>{t.side}</Badge></td>
                    <td>{t.entryPrice?.toFixed(5)}</td>
                    <td>{t.exitPrice?.toFixed(5)}</td>
                    <td>{t.volume}</td>
                    <td className={t.profit >= 0 ? 'green' : 'red'} style={{ fontWeight: 700 }}>${t.profit}</td>
                    <td className="muted">{t.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </>
      )}

      <div style={{ height: 16 }} />
      <Panel title="Strategy Comparison" sub="Head-to-head across all strategies">
        <table>
          <thead><tr><th>Strategy</th><th>Net Profit</th><th>Return</th><th>Win Rate</th><th>PF</th><th>Max DD</th><th>Trades</th></tr></thead>
          <tbody>
            {(compare || []).map((c) => (
              <tr key={c.strategy}>
                <td style={{ fontWeight: 600 }}>{c.strategy}</td>
                <td className={c.netProfit >= 0 ? 'green' : 'red'} style={{ fontWeight: 700 }}>${c.netProfit}</td>
                <td>{c.returnPct}%</td>
                <td>{c.winRate}%</td>
                <td>{c.profitFactor}</td>
                <td>{c.maxDrawdown}%</td>
                <td>{c.totalTrades}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </div>
  );
}
