import { useState, useEffect } from 'react';
import { api } from './api';
import './App.css';

export default function App() {
  const [token, setToken] = useState(localStorage.getItem('token'));
  const [role, setRole] = useState(localStorage.getItem('role'));
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [isRegister, setIsRegister] = useState(false);
  const [jobs, setJobs] = useState<any[]>([]);
  const [dashboard, setDashboard] = useState<any>(null);
  const [msg, setMsg] = useState('');

  useEffect(() => { if (token) loadData(); }, [token]);

  const loadData = async () => {
    try {
      const j = await api.getJobs();
      setJobs(j.jobs);
      if (role === 'RECRUITER' || role === 'ADMIN') {
        const d = await api.getDashboard();
        setDashboard(d);
      }
    } catch (err: any) { setMsg(err.message); }
  };

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = isRegister
        ? await api.register({ email, password, role: 'CANDIDATE', full_name: fullName })
        : await api.login({ email, password });
      localStorage.setItem('token', res.token);
      localStorage.setItem('role', res.role);
      setToken(res.token);
      setRole(res.role);
    } catch (err: any) { setMsg(err.message); }
  };

  const logout = () => { localStorage.clear(); setToken(null); setRole(null); };

  const handleApply = async (jobId: string) => {
    try {
      const res = await api.apply(jobId);
      setMsg(`Applied! Match Score: ${res.match_score}%`);
    } catch (err: any) { setMsg(err.message); }
  };

  if (!token) {
    return (
      <div className="container">
        <div className="card auth-card">
          <h2>Global Talent Platform</h2>
          <form onSubmit={handleAuth}>
            {isRegister && <input placeholder="Full Name" value={fullName} onChange={e => setFullName(e.target.value)} required />}
            <input type="email" placeholder="Email" value={email} onChange={e => setEmail(e.target.value)} required />
            <input type="password" placeholder="Password" value={password} onChange={e => setPassword(e.target.value)} required />
            <button type="submit">{isRegister ? 'Register' : 'Login'}</button>
          </form>
          <p className="toggle" onClick={() => setIsRegister(!isRegister)}>
            {isRegister ? 'Already have an account? Login' : 'Need an account? Register'}
          </p>
          {msg && <p className="error">{msg}</p>}
        </div>
      </div>
    );
  }

  return (
    <div className="container">
      <header>
        <h1>Dashboard</h1>
        <div>
          <span className="role-badge">{role}</span>
          <button onClick={logout} className="logout-btn">Logout</button>
        </div>
      </header>
      {msg && <div className="alert">{msg}</div>}
      <div className="grid">
        <div className="card">
          <h3>Open Jobs</h3>
          {jobs.length === 0 && <p>No jobs found.</p>}
          {jobs.map(j => (
            <div key={j.id} className="job-item">
              <h4>{j.title}</h4>
              <p>{j.seniority} • {j.location || 'Remote'} • {j.required_years_experience} yrs exp</p>
              {role === 'CANDIDATE' && <button onClick={() => handleApply(j.id)}>Apply</button>}
            </div>
          ))}
        </div>
        {(role === 'RECRUITER' || role === 'ADMIN') && dashboard && (
          <div className="card">
            <h3>Analytics</h3>
            <ul className="stats">
              <li>Total Candidates: <b>{dashboard.total_candidates}</b></li>
              <li>Awaiting Review: <b>{dashboard.awaiting_review}</b></li>
              <li>Interview Conversion: <b>{dashboard.interview_conversion_rate_pct}%</b></li>
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}