import { useState } from 'react';
import { api, navigate, useApp } from '../lib';
import { Link, Problem } from '../ui';

function AuthForm({ title, endpoint, fields, button, next, footer }) {
  const { setUser } = useApp();
  const [values, setValues] = useState({});
  const [state, setState] = useState({});
  const submit = async (e) => {
    e.preventDefault();
    setState({ busy: true });
    try {
      const { user } = await api(endpoint, values);
      setUser(user);
      navigate(next?.startsWith('/') && !next.startsWith('//') ? next : '/dashboard');
    } catch (error) { setState({ error: error.message }); }
  };
  return (
    <div className="wrap form-narrow">
      <h2>{title}</h2>
      {state.error && <Problem text={state.error} />}
      <form className="panel" onSubmit={submit}>
        {fields.map(([name, label, kind]) => (
          <label className="field" key={name}>{label}
            <input required type={kind || 'text'} onChange={(e) => setValues({ ...values, [name]: e.target.value })} /></label>
        ))}
        <button className="btn" style={{ width: '100%' }} disabled={state.busy}>{button}</button>
      </form>
      <p className="small">{footer}</p>
    </div>
  );
}

export const Login = ({ next }) => (
  <AuthForm title="Welcome back." endpoint="login/" button="Log in" next={next}
    fields={[['email', 'E-mail', 'email'], ['password', 'Password', 'password']]}
    footer={<Link to={'/register' + (next ? `?next=${next}` : '')}>New here? Create a student account.</Link>} />
);

export const Register = ({ next }) => (
  <AuthForm title="Start your London chapter." endpoint="register/" button="Create my account" next={next}
    fields={[['first_name', 'First name'], ['last_name', 'Last name'], ['email', 'E-mail', 'email'],
      ['password', 'Password', 'password'], ['password_again', 'Password again', 'password']]}
    footer={<Link to="/login">I already have an account.</Link>} />
);
