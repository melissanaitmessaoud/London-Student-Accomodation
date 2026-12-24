// API layer, tiny router and shared hooks
import { createContext, useContext, useEffect, useState } from 'react';

const cookie = (name) => (document.cookie.match('(^|; )' + name + '=([^;]*)') || [])[2] || '';

export async function api(path, data) {
  const options = data === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': cookie('csrftoken') },
    body: JSON.stringify(data),
  };
  let response;
  try {
    response = await fetch('/api/' + path, options);
  } catch {
    throw new Error('We cannot reach the server. Is it running?');
  }
  const json = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(json.error || 'Something went wrong. Please try again.');
    error.status = response.status;
    throw error;
  }
  return json;
}

export function useFetch(path) {
  const [state, setState] = useState({ loading: true });
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    if (!path) return undefined;
    let alive = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    api(path).then((data) => alive && setState({ data, loading: false }))
      .catch((e) => alive && setState({ error: e.message, loading: false }));
    return () => { alive = false; };
  }, [path, turn]);
  return { ...state, reload: () => setTurn((t) => t + 1) };
}

export function navigate(to) {
  window.history.pushState({}, '', '/app' + to);
  window.dispatchEvent(new PopStateEvent('popstate'));
  window.scrollTo(0, 0);
}

export function useLocation() {
  const read = () => ({
    path: window.location.pathname.replace(/^\/app/, '').replace(/\/$/, '') || '/',
    query: new URLSearchParams(window.location.search),
  });
  const [location, setLocation] = useState(read);
  useEffect(() => {
    const update = () => setLocation(read());
    window.addEventListener('popstate', update);
    return () => window.removeEventListener('popstate', update);
  }, []);
  return location;
}

export const App = createContext(null);
export const useApp = () => useContext(App);

export const money = (n) => (n == null ? 'Price on request' : '£' + Math.round(n).toLocaleString('en-GB'));
export const slug = (s) => s.toLowerCase().replace(/[^a-z]+/g, '-');
export const longDate = (d) => new Date(d).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
export const clock = (d) => new Date(d).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' });
