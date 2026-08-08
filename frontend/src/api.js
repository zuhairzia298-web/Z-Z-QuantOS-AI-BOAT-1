import { useEffect, useState, useCallback } from 'react';

const BASE = '/api';

export async function api(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts
  });
  if (!res.ok) {
    let body;
    try { body = await res.json(); } catch (e) { body = {}; }
    throw new Error(body.error?.message || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const get = (p) => api(p);
export const post = (p, body) => api(p, { method: 'POST', body: JSON.stringify(body) });

export function useFetch(path, deps = []) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const refresh = useCallback(() => {
    setLoading(true);
    get(path).then(setData).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, [path]);
  useEffect(() => { refresh(); }, [refresh, ...deps]);
  return { data, loading, error, refresh };
}

export function useLive(channel, handler, enabled = true) {
  useEffect(() => {
    if (!enabled) return undefined;
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.onopen = () => ws.send(JSON.stringify({ type: 'subscribe', channel }));
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data);
        if (msg.type === 'data' && msg.channel === channel) handler(msg.data);
      } catch (err) { /* ignore */ }
    };
    return () => ws.close();
  }, [channel, handler, enabled]);
}

export function useLiveQuotes() {
  const [quotes, setQuotes] = useState({});
  const handler = useCallback((tick) => {
    setQuotes((prev) => ({ ...prev, [tick.symbol]: tick }));
  }, []);
  useLive('market', handler);
  return quotes;
}

export const fmt = (n, digits = 5) => (n == null ? '—' : Number(n).toFixed(digits));
export const fmtPct = (n, digits = 2) => (n == null ? '—' : `${Number(n) >= 0 ? '+' : ''}${Number(n).toFixed(digits)}%`);
export const fmtMoney = (n) => (n == null ? '—' : `$${Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 })}`);
export const fmtTime = (t) => (t == null ? '—' : new Date(t).toLocaleString());
