import { useState } from 'react';
import { longDate } from './lib';

export const dayKey = (d) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London' }).format(new Date(d));

export default function Calendar({ open, value, onChange }) {
  const first = value || Object.keys(open).sort()[0];
  const [month, setMonth] = useState(() => { const d = first ? new Date(first) : new Date(); return new Date(d.getFullYear(), d.getMonth(), 1); });
  const year = month.getFullYear(), m = month.getMonth();
  const blanks = (month.getDay() + 6) % 7;
  const days = new Date(year, m + 1, 0).getDate();
  const move = (n) => setMonth(new Date(year, m + n, 1));
  return (
    <div>
      <div className="cal-head">
        <button type="button" className="btn ghost" aria-label="Previous month" onClick={() => move(-1)}>‹</button>
        <strong>{month.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })}</strong>
        <button type="button" className="btn ghost" aria-label="Next month" onClick={() => move(1)}>›</button>
      </div>
      <div className="cal">
        {['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'].map((d) => <small key={d}>{d}</small>)}
        {Array.from({ length: blanks }, (_, i) => <span key={'b' + i} />)}
        {Array.from({ length: days }, (_, i) => {
          const key = `${year}-${String(m + 1).padStart(2, '0')}-${String(i + 1).padStart(2, '0')}`;
          const free = !!open[key];
          return <button type="button" key={key} disabled={!free} aria-pressed={value === key} aria-label={`${longDate(key)}${free ? ', available' : ', unavailable'}`}
            className={(free ? 'open' : '') + (value === key ? ' on' : '')} onClick={() => onChange(key)}>{i + 1}</button>;
        })}
      </div>
      <p className="muted small">Shaded days have open viewing times.</p>
    </div>
  );
}
