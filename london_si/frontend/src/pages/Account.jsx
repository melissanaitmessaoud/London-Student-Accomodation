import { useEffect, useState } from 'react';
import { api, clock, longDate, navigate, useApp, useFetch } from '../lib';
import { HomeCard, Link, Loading, Problem } from '../ui';

function Gate({ studentOnly, children }) {
  const { user } = useApp();
  if (!user) return <div className="wrap form-narrow"><h2>Log in first.</h2><Link className="btn" to="/login">Log in</Link></div>;
  if (studentOnly && !user.isStudent) return <div className="wrap section"><h2>This page is for students.</h2><a className="btn" href="/">Open the staff workspace</a></div>;
  return children;
}

export const Dashboard = () => <Gate><DashboardBody /></Gate>;
function DashboardBody() {
  const { user } = useApp();
  const { data, error, loading } = useFetch('dashboard/');
  return (
    <div className="wrap section" style={{ paddingTop: 30 }}>
      <div className="eyebrow">{user.role || 'Member'}</div>
      <h2>Good to see you, {user.name.split(' ')[0] || user.email}.</h2>
      {loading && <Loading />}{error && <Problem text={error} />}
      {data && <>
        <div className="stats">{data.cards.map((c) => (
          // cards point at pages of the Django workspace
          c.url ? <a key={c.label} href={c.url}><span className="muted small">{c.label}</span><b>{c.value}</b></a>
            : <div className="stat" key={c.label}><span className="muted small">{c.label}</span><b>{c.value}</b></div>
        ))}</div>
        <h3 style={{ marginTop: 36 }}>Recent messages</h3>
        <ul className="list">{data.notifications.map((n, i) => <li key={i}><span>{n.message}</span><span className="muted small">{n.date}</span></li>)}
          {data.notifications.length === 0 && <li className="muted">Nothing new.</li>}</ul>
        {user.isStaff && <p style={{ marginTop: 30 }}><a className="btn" href="/">Open the staff workspace</a></p>}
      </>}
    </div>
  );
}

const PROFILE = [['first_name', 'First name'], ['last_name', 'Last name'], ['phone', 'Phone'], ['current_address', 'Current address'],
  ['student_number', 'Student number'], ['course', 'Course'], ['academic_level', 'Level of study'],
  ['study_start_date', 'Studies start', 'date'], ['expected_arrival_date', 'Arriving in London', 'date'], ['emergency_contact', 'Emergency contact']];

function Profile() {
  const meta = useFetch('meta/');
  const [values, setValues] = useState(null);
  const [message, setMessage] = useState({});
  useEffect(() => { api('profile/').then((d) => setValues(d.profile)).catch((e) => setMessage({ error: e.message })); }, []);
  const set = (key) => (e) => setValues({ ...values, [key]: e.target.value });
  const save = (e) => {
    e.preventDefault();
    api('profile/', values).then(() => setMessage({ ok: 'Saved.' })).catch((x) => setMessage({ error: x.message }));
  };
  if (!values) return message.error ? <Problem text={message.error} /> : <Loading />;
  return (
    <form className="panel" onSubmit={save}>
      {message.error && <Problem text={message.error} />}{message.ok && <div className="notice">{message.ok}</div>}
      <div className="filters" style={{ marginTop: 0 }}>
        {PROFILE.map(([key, label, kind]) => <label className="field" key={key}>{label}<input type={kind || 'text'} value={values[key] || ''} onChange={set(key)} /></label>)}
        <label className="field">University<select value={values.university} onChange={set('university')}><option value="">Choose</option>{meta.data?.universities.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></label>
      </div>
      <button className="btn">Save profile</button> <a className="btn ghost" href="/my/documents/">My documents</a>
    </form>
  );
}

const STAGES = ['Sent', 'Review', 'Decision'];
const stageOf = (status) => (['draft', 'incomplete'].includes(status) ? 0
  : ['submitted', 'under_review'].includes(status) ? 1 : 2);

function Progress({ status }) {
  const now = stageOf(status);
  return <ol className="progress">{STAGES.map((s, i) => <li key={s} className={i <= now ? 'done' : ''}>{s}</li>)}</ol>;
}

function Requests() {
  const viewings = useFetch('viewings/');
  const applications = useFetch('applications/');
  const [error, setError] = useState('');
  const act = (path, data, list) => api(path, data).then(() => list.reload()).catch((e) => setError(e.message));
  return (
    <>
      {error && <Problem text={error} />}
      <h3>Viewing requests</h3>
      <ul className="list">
        {viewings.data?.viewings.map((v) => (
          <li key={v.id}><span><strong>{v.residence}</strong><br />{longDate(v.startsAt)}, {clock(v.startsAt)}</span>
            <span>{v.statusLabel}{['requested', 'confirmed'].includes(v.status) && <> <button className="chip" onClick={() => act(`viewings/${v.id}/cancel/`, {}, viewings)}>Cancel</button></>}</span></li>
        ))}
        {viewings.data?.viewings.length === 0 && <li className="muted">No viewing requested yet.</li>}
      </ul>
      <h3 style={{ marginTop: 30 }}>Applications</h3>
      <ul className="list">
        {applications.data?.applications.map((a) => (
          <li key={a.id} style={{ flexWrap: 'wrap' }}>
            <span><strong>{a.residences.join(', ') || a.period}</strong><br />{a.arrival} to {a.departure}
              {a.status === 'incomplete' && <><br /><span className="small">Still missing: {a.missing.join(', ')}. <a href={`/my/applications/${a.id}/`}>Complete it</a></span></>}</span>
            <span className={'pill ' + a.status}>{a.statusLabel}</span>
            <Progress status={a.status} />
            {a.proposals.filter((p) => p.status === 'pending').map((p) => (
              <div className="notice" key={p.id} style={{ width: '100%' }}>We can offer you room {p.room}, arriving {p.arrival}.{' '}
                <button className="chip on" onClick={() => act(`proposals/${p.id}/`, { accept: true }, applications)}>Accept</button>{' '}
                <button className="chip" onClick={() => act(`proposals/${p.id}/`, { accept: false }, applications)}>Decline</button></div>
            ))}
          </li>
        ))}
        {applications.data?.applications.length === 0 && <li className="muted">No application yet.</li>}
      </ul>
      <p><a className="btn ghost" href="/my/stay/">Agreements and payments</a></p>
    </>
  );
}

function Saved() {
  const { favourites } = useApp();
  const { data, loading } = useFetch('homes/');
  if (loading) return <Loading />;
  const list = data?.homes.filter((h) => favourites.includes(h.id)) || [];
  return list.length ? <div className="grid">{list.map((h) => <HomeCard key={h.id} home={h} />)}</div>
    : <p className="muted">No saved homes with free rooms. Tap a heart while you explore.</p>;
}

export const Account = () => <Gate studentOnly><AccountBody /></Gate>;
function AccountBody() {
  const { user, favourites } = useApp();
  const [tab, setTab] = useState('Requests');
  const tabs = { Requests: <Requests />, Saved: <Saved />, Profile: <Profile /> };
  return (
    <div className="wrap" style={{ paddingTop: 30 }}>
      <div className="eyebrow">{user.name || user.email}</div>
      <h2>Your London, so far.</h2>
      <div className="account">
        <nav className="account-side" aria-label="Account">
          {Object.keys(tabs).map((t) => <button key={t} aria-current={t === tab ? 'page' : undefined} onClick={() => setTab(t)}>{t}{t === 'Saved' && favourites.length ? ` (${favourites.length})` : ''}</button>)}
          <a href="/my/documents/">Documents</a>
          <a href="/my/stay/">Agreements and payments</a>
          <a href="/maintenance/">Maintenance</a>
          <Link to="/dashboard">Dashboard</Link>
        </nav>
        <div>{tabs[tab]}</div>
      </div>
    </div>
  );
}

export const Apply = (props) => <Gate studentOnly><ApplyBody {...props} /></Gate>;
function ApplyBody({ residence, type, arrival, departure }) {
  const home = useFetch(`homes/${residence}/${type}/`);
  const meta = useFetch('meta/');
  const [values, setValues] = useState({ academic_period: '', arrival_date: arrival || '', departure_date: departure || '', budget: '', preferences: '' });
  const [error, setError] = useState('');
  const set = (key) => (e) => setValues({ ...values, [key]: e.target.value });
  if (home.loading || meta.loading) return <div className="wrap section"><Loading /></div>;
  if (home.error || meta.error) return <div className="wrap section"><Problem text={home.error || meta.error} /></div>;
  const h = home.data.home;
  const submit = (e) => {
    e.preventDefault();
    api('applications/', { ...values, type: h.type, residence: h.code })
      .then(() => navigate('/account')).catch((x) => setError(x.message));
  };
  return (
    <div className="wrap form-narrow">
      <div className="eyebrow">{h.typeLabel} · {h.borough}</div>
      <h2>Apply for {h.name}.</h2>
      {error && <Problem text={error} />}
      <form className="panel" onSubmit={submit}>
        <label className="field">Academic period<select required value={values.academic_period} onChange={set('academic_period')}><option value="">Choose</option>{meta.data.periods.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}</select></label>
        <label className="field">Arrival<input required type="date" value={values.arrival_date} onChange={set('arrival_date')} /></label>
        <label className="field">Departure<input required type="date" value={values.departure_date} onChange={set('departure_date')} /></label>
        <label className="field">Weekly budget (£)<input type="number" min="0" value={values.budget} onChange={set('budget')} /></label>
        <label className="field">Preferences<textarea rows="3" value={values.preferences} onChange={set('preferences')} /></label>
        <button className="btn" style={{ width: '100%' }}>Send application</button>
      </form>
    </div>
  );
}
