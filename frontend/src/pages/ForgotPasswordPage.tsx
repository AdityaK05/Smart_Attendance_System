import { useState } from 'react';
import { Link } from 'react-router-dom';
import { forgotPassword } from '../services/auth.service';
import { usePageMeta } from '../hooks/usePageMeta';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { ErrorMessage } from '../components/ui/ErrorMessage';
import { getErrorDetail } from '../types/api';

export function ForgotPasswordPage() {
  const [loginId, setLoginId] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  usePageMeta({
    title: 'Reset password — SmartAttend',
    description: 'Request a password reset link for your SmartAttend account.',
    noIndex: true,
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);
    try {
      await forgotPassword(loginId);
      setSuccess(true);
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not process your request right now.'));
    } finally {
      setIsLoading(false);
    }
  };

  if (success) {
    return (
      <div className="space-y-4">
        <h1 className="font-display text-3xl text-ink">Check your inbox</h1>
        <p className="text-sm font-semibold text-muted leading-relaxed">
          If that account exists, we sent a password reset link. Students and teachers without
          email can ask their HOD for a temporary password.
        </p>
        <Link
          to="/login"
          className="inline-flex items-center justify-center min-h-[44px] px-5 rounded-[12px] border-2 border-border-ink bg-surface text-ink text-sm font-extrabold"
        >
          Back to sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <h1 className="font-display text-3xl text-ink">Reset password</h1>
        <p className="text-sm font-semibold text-muted">
          Enter your login ID and we will start the reset process.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <ErrorMessage message={error} />
        <Input
          label="Login ID (email or USN)"
          type="text"
          value={loginId}
          onChange={(e) => setLoginId(e.target.value)}
          required
        />
        <Button type="submit" className="w-full" isLoading={isLoading}>
          Send reset link
        </Button>
        <div className="text-center">
          <Link to="/login" className="text-sm font-extrabold text-muted hover:text-ink">
            Back to sign in
          </Link>
        </div>
      </form>
    </div>
  );
}
