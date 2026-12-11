import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import userEvent from '@testing-library/user-event';
import RegisterForm from '../components/RegisterForm';

// RegisterForm renders <Link> for Terms/Privacy, so it needs a Router context.
function setup(overrides = {}) {
  const props = {
    username: '', setUsername: vi.fn(),
    email: '', setEmail: vi.fn(),
    password: '', setPassword: vi.fn(),
    confirmPassword: '', setConfirmPassword: vi.fn(),
    acceptedTerms: false, setAcceptedTerms: vi.fn(),
    onSubmit: vi.fn((e) => e.preventDefault()),
    error: '', submitting: false,
    ...overrides,
  };
  render(
    <MemoryRouter>
      <RegisterForm {...props} />
    </MemoryRouter>,
  );
  return props;
}

describe('RegisterForm', () => {
  it('renders all core fields', () => {
    setup();
    expect(screen.getByLabelText(/^username$/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^email$/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument();
  });

  it('links to Terms of Service and Privacy Policy', () => {
    setup();
    expect(screen.getByRole('link', { name: /terms of service/i })).toHaveAttribute('href', '/terms');
    expect(screen.getByRole('link', { name: /privacy policy/i })).toHaveAttribute('href', '/privacy');
  });

  it('shows a disabled/"Creating account…" submit button while submitting', () => {
    setup({ submitting: true });
    const button = screen.getByRole('button', { name: /creating account/i });
    expect(button).toBeDisabled();
  });

  it('toggles acceptedTerms via the checkbox', async () => {
    const user = userEvent.setup();
    const props = setup();
    await user.click(screen.getByRole('checkbox'));
    expect(props.setAcceptedTerms).toHaveBeenCalledWith(true);
  });

  it('displays a passed-in error message', () => {
    setup({ error: 'Passwords do not match.' });
    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument();
  });
});
