import { useState, useEffect } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { resetPassword } from '../services/auth.service';
import { usePageMeta } from '../hooks/usePageMeta';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { ErrorMessage } from '../components/ui/ErrorMessage';
import { getErrorDetail } from '../types/api';

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');
  const navigate = useNavigate();

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  usePageMeta({
    title: 'Set new password — SmartAttend',
    description: 'Choose a new password for your SmartAttend account.',
    noIndex: true,
  });

  useEffect(() => {
    if (!token) setError('Invalid or missing reset link.');
  }, [token]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setError('');
    setIsLoading(true);
    try {
      await resetPassword(token, password);
      setSuccess(true);
      window.setTimeout(() => navigate('/login'), 2500);
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not reset your password.'));
    } finally {
      setIsLoading(false);
    }
  };

  if (success) {
    return (
      <div className="space-y-4">
        <h1 className="font-display text-3xl text-ink">Password updated</h1>
        <p className="text-sm font-semibold text-muted">Sending you to sign in...</p>
        <Link to="/login" className="text-sm font-extrabold text-blue hover:underline">
          Sign in now
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <h1 className="font-display text-3xl text-ink">Set new password</h1>
        <p className="text-sm font-semibold text-muted">
          Use at least 10 characters with upper and lower case letters, a number, and a symbol.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <ErrorMessage message={error} />
        <Input
          label="New password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          minLength={10}
          disabled={!token}
        />
        <Input
          label="Confirm new password"
          type="password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          required
          minLength={10}
          disabled={!token}
        />
        <Button type="submit" className="w-full" isLoading={isLoading} disabled={!token}>
          Save password
        </Button>
      </form>
    </div>
  );
}
