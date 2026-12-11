import './AuthForm.css';

export default function LoginForm({
  username, setUsername, password, setPassword,
  otp, setOtp, twoFactorRequired,
  onSubmit, error, submitLabel,
}) {
  return (
    <form onSubmit={onSubmit} className="auth-form">
      <div className="auth-field">
        <label htmlFor="login-username">Username</label>
        <input
          id="login-username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
          disabled={twoFactorRequired}
        />
      </div>
      <div className="auth-field">
        <label htmlFor="login-password">Password</label>
        <input
          id="login-password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          disabled={twoFactorRequired}
        />
      </div>

      {twoFactorRequired && (
        <div className="auth-field">
          <label htmlFor="login-otp">Authenticator code</label>
          <input
            id="login-otp"
            value={otp}
            onChange={(e) => setOtp(e.target.value)}
            inputMode="numeric"
            maxLength={6}
            placeholder="123456"
            autoFocus
            required
          />
          <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginTop: '0.35rem' }}>
            Enter the 6-digit code from your authenticator app.
          </p>
        </div>
      )}

      {error && <p className="auth-error">{error}</p>}

      <button type="submit" className="btn btn-primary auth-submit">{submitLabel}</button>
    </form>
  );
}
