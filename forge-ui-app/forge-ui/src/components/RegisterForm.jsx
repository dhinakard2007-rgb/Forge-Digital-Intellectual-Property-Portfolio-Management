import { Link } from 'react-router-dom';
import './AuthForm.css';

export default function RegisterForm({
  username, setUsername,
  email, setEmail,
  password, setPassword,
  confirmPassword, setConfirmPassword,
  acceptedTerms, setAcceptedTerms,
  onSubmit, error, submitting,
}) {
  return (
    <form onSubmit={onSubmit} className="auth-form">
      <div className="auth-field">
        <label htmlFor="register-username">Username</label>
        <input id="register-username" value={username} onChange={(e) => setUsername(e.target.value)} required />
      </div>
      <div className="auth-field">
        <label htmlFor="register-email">Email</label>
        <input id="register-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      </div>
      <div className="auth-field">
        <label htmlFor="register-password">Password</label>
        <input id="register-password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={6} required />
      </div>
      <div className="auth-field">
        <label htmlFor="register-confirm-password">Confirm password</label>
        <input id="register-confirm-password" type="password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} minLength={6} required />
      </div>

      <div className="auth-field" style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
        <input
          type="checkbox"
          id="acceptedTerms"
          checked={acceptedTerms}
          onChange={(e) => setAcceptedTerms(e.target.checked)}
          style={{ marginTop: '0.2rem' }}
          required
        />
        <label htmlFor="acceptedTerms" style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
          I have read and accept the <Link to="/terms">Terms of Service</Link> and{' '}
          <Link to="/privacy">Privacy Policy</Link>.
        </label>
      </div>

      {error && <p className="auth-error">{error}</p>}

      <button type="submit" className="btn btn-primary auth-submit" disabled={submitting}>
        {submitting ? 'Creating account…' : 'Create account'}
      </button>
    </form>
  );
}
