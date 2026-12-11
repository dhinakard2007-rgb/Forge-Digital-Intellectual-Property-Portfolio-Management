import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import LoginForm from '../components/LoginForm';

// Run: npm test  (requires `npm install` first — see README "Testing" section)

function setup(overrides = {}) {
  const props = {
    username: '', setUsername: vi.fn(),
    password: '', setPassword: vi.fn(),
    otp: '', setOtp: vi.fn(),
    twoFactorRequired: false,
    onSubmit: vi.fn((e) => e.preventDefault()),
    error: '', submitLabel: 'Log in',
    ...overrides,
  };
  render(<LoginForm {...props} />);
  return props;
}

describe('LoginForm', () => {
  it('renders username and password fields, but not the OTP field by default', () => {
    setup();
    expect(screen.getByLabelText(/username/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.queryByLabelText(/authenticator code/i)).not.toBeInTheDocument();
  });

  it('shows the authenticator code field once twoFactorRequired is true', () => {
    setup({ twoFactorRequired: true });
    expect(screen.getByLabelText(/authenticator code/i)).toBeInTheDocument();
  });

  it('disables username/password once a 2FA challenge is pending', () => {
    setup({ twoFactorRequired: true });
    expect(screen.getByLabelText(/username/i)).toBeDisabled();
    expect(screen.getByLabelText(/password/i)).toBeDisabled();
  });

  it('calls setUsername/setPassword as the user types', async () => {
    const user = userEvent.setup();
    const props = setup();
    await user.type(screen.getByLabelText(/username/i), 'a');
    expect(props.setUsername).toHaveBeenCalledWith('a');
  });

  it('displays a passed-in error message', () => {
    setup({ error: 'Invalid two-factor code.' });
    expect(screen.getByText('Invalid two-factor code.')).toBeInTheDocument();
  });

  it('calls onSubmit when the form is submitted', async () => {
    const user = userEvent.setup();
    const props = setup();
    await user.click(screen.getByRole('button', { name: /log in/i }));
    expect(props.onSubmit).toHaveBeenCalled();
  });
});
