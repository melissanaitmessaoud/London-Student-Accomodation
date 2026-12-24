import { useEffect, useMemo, useState } from 'react';
import { api, clock, longDate, money, useApp, useFetch } from '../lib';
import { Link, Loading, Photo, Problem } from '../ui';
import Calendar, { dayKey } from '../Calendar';

export default function Viewing({ residence, type, initialDay }) {
  const { user } = useApp();
  const home = useFetch(`homes/${residence}/${type}/`);
  const slots = useFetch(`residences/${residence}/slots/`);
  const [day, setDay] = useState('');
  const [slot, setSlot] = useState(null);
  const [step, setStep] = useState(1);
  const [form, setForm] = useState({ name: user?.name || '', phone: '', message: '' });
  const [status, setStatus] = useState({});
  const open = useMemo(() => {
    const map = {};
    slots.data?.slots.filter((s) => s.free > 0).forEach((s) => (map[dayKey(s.startsAt)] ||= []).push(s));
    return map;
  }, [slots.data]);
  // a day picked on the property page is preselected once the times have loaded
  useEffect(() => { if (initialDay && open[initialDay]) setDay(initialDay); }, [open, initialDay]);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const send = async () => {
    setStatus({ busy: true });
    try {
      await api('viewings/', { ...form, slot: slot.id, type: home.data.home.type });
      setStatus({}); setStep(4);
    } catch (e) {
      setStatus({ error: e.message });
      if (e.status === 409) { slots.reload(); setSlot(null); setStep(1); }
    }
  };

  if (home.loading || (slots.loading && !slots.data)) return <div className="wrap section"><Loading /></div>;
  if (home.error || slots.error) return <div className="wrap section"><Problem text={home.error || slots.error} /></div>;
  const h = home.data.home;
  const when = slot && `${longDate(slot.startsAt)} at ${clock(slot.startsAt)} (London time)`;
  return (
    <div className="wrap" style={{ maxWidth: 560, paddingTop: 30 }}>
      <div className="eyebrow">{step < 4 ? `Step ${step} of 3` : 'All set'}</div>
      <h2>{step < 4 ? 'Come and see it.' : 'Your request is on its way.'}</h2>
      <div className="panel" style={{ display: 'flex', gap: 14, padding: 12, marginBottom: 18 }}>
        <div className="thumb" style={{ width: 90, height: 80, flex: 'none', borderRadius: 14, overflow: 'hidden' }}><Photo src={h.photos[0]} fallback={`type-${h.type}`} alt={h.name} /></div>
        <div><strong>{h.name}</strong><div className="muted small">{h.typeLabel} · {h.borough}</div><div>{money(h.weekly)} a week</div></div>
      </div>
      {status.error && <Problem text={status.error} />}

      {step === 1 && (
        <div className="panel">
          {Object.keys(open).length === 0 ? <p>No viewing times are open for this residence yet. You can still <Link to={`/apply/${residence}/${type}`}>apply for the home</Link>.</p> : (
            <>
              <Calendar open={open} value={day} onChange={(d) => { setDay(d); setSlot(null); }} />
              {day && <><h3>{longDate(day)}</h3><div className="chips">{open[day].map((s) => (
                <button key={s.id} className={'chip' + (slot?.id === s.id ? ' on' : '')} onClick={() => setSlot(s)}>{clock(s.startsAt)}</button>
              ))}</div></>}
              <p style={{ marginTop: 18 }}><button className="btn" disabled={!slot} onClick={() => setStep(2)}>Continue</button></p>
            </>
          )}
        </div>
      )}
      {step === 2 && (user ? (
        <form className="panel" onSubmit={(e) => { e.preventDefault(); setStep(3); }}>
          <label className="field">Your name<input required value={form.name} onChange={set('name')} /></label>
          <label className="field">Phone<input required type="tel" value={form.phone} onChange={set('phone')} /></label>
          <label className="field">Anything we should know?<textarea rows="3" value={form.message} onChange={set('message')} /></label>
          <button className="btn">Review</button> <button type="button" className="btn ghost" onClick={() => setStep(1)}>Back</button>
        </form>
      ) : (
        <div className="panel"><p>Create an account or log in so you can follow your request.</p>
          <Link className="btn" to={`/login?next=/viewing/${residence}/${type}`}>Log in</Link>{' '}
          <Link className="btn ghost" to={`/register?next=/viewing/${residence}/${type}`}>Create account</Link></div>
      ))}
      {step === 3 && (
        <div className="panel">
          <ul className="list"><li><span>When</span><strong>{when}</strong></li><li><span>Name</span><span>{form.name}</span></li><li><span>Phone</span><span>{form.phone}</span></li></ul>
          <p className="muted small">This is a request. Our team confirms it before the visit.</p>
          <button className="btn" disabled={status.busy} onClick={send}>{status.busy ? 'Sending…' : 'Send request'}</button>{' '}
          <button className="btn ghost" onClick={() => setStep(2)}>Back</button>
        </div>
      )}
      {step === 4 && (
        <div className="panel"><p><strong>{when}</strong></p><p>Status: requested. You will find it in your dashboard and account.</p>
          <Link to={user?.isStudent ? '/account' : '/explore'} className="btn">{user?.isStudent ? 'See my requests' : 'Keep exploring'}</Link></div>
      )}
    </div>
  );
}
