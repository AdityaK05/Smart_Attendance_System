import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { usePageMeta } from '../hooks/usePageMeta';
import { changePassword } from '../services/auth.service';
import { setToken, setCsrfToken } from '../lib/api-client';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { ErrorMessage } from '../components/ui/ErrorMessage';
import { getErrorDetail } from '../types/api';

export function ChangePasswordPage() {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();

  usePageMeta({
    title: 'Change password — SmartAttend',
    description: 'Update your SmartAttend account password.',
    noIndex: true,
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      setError('New passwords do not match.');
      return;
    }
    setError('');
    setIsLoading(true);
    try {
      const res = (await changePassword(currentPassword, newPassword)) as {
        message: string;
        access_token?: string;
        csrf_token?: string;
      };
      if (res.access_token) setToken(res.access_token);
      if (res.csrf_token) setCsrfToken(res.csrf_token);
      await refreshUser();

      if (user?.role === 'primary_admin') navigate('/admin');
      else if (user?.role === 'hod') navigate('/hod');
      else if (user?.role === 'teacher') navigate('/teacher');
      else if (user?.role === 'student') navigate('/student');
      else navigate('/');
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not update your password.'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <h1 className="font-display text-3xl text-ink">Change password</h1>
        <p className="text-sm font-semibold text-muted">
          {user?.must_change_password
            ? 'Please set your own password before opening your dashboard.'
            : 'Use at least 10 characters with upper and lower case letters, a number, and a symbol.'}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <ErrorMessage message={error} />
        <Input
          label="Current password"
          type="password"
          value={currentPassword}
          onChange={(e) => setCurrentPassword(e.target.value)}
          required
          autoComplete="current-password"
        />
        <Input
          label="New password"
          type="password"
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          required
          minLength={10}
          autoComplete="new-password"
        />
        <Input
          label="Confirm new password"
          type="password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          required
          minLength={10}
          autoComplete="new-password"
        />
        <Button type="submit" className="w-full" isLoading={isLoading}>
          Update password
        </Button>
      </form>
    </div>
  );
}
