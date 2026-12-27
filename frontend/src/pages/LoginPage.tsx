import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { usePageMeta } from '../hooks/usePageMeta';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { ErrorMessage } from '../components/ui/ErrorMessage';
import { getErrorDetail } from '../types/api';

export function LoginPage() {
  const [loginId, setLoginId] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  usePageMeta({
    title: 'Sign in — SmartAttend',
    description: 'Sign in to SmartAttend with your email, employee ID, or USN.',
    noIndex: true,
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      const res = await login(loginId, password);
      if (res.requires_password_change) {
        navigate('/change-password');
      } else if (res.role === 'primary_admin') {
        navigate('/admin');
      } else if (res.role === 'hod') {
        navigate('/hod');
      } else if (res.role === 'teacher') {
        navigate('/teacher');
      } else if (res.role === 'student') {
        navigate('/student');
      } else {
        navigate('/');
      }
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not sign you in. Check your login ID and password.'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="font-display text-3xl text-ink">Sign in</h1>
        <p className="text-sm font-semibold text-muted">
          Use your college email, employee ID, or USN.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <ErrorMessage message={error} />

        <Input
          label="Login ID (email, employee ID, or USN)"
          type="text"
          value={loginId}
          onChange={(e) => setLoginId(e.target.value)}
          required
          autoComplete="username"
        />

        <Input
          label="Password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          autoComplete="current-password"
        />

        <div className="flex items-center justify-end">
          <Link to="/forgot-password" className="text-sm font-extrabold text-link hover:underline">
            Forgot your password?
          </Link>
        </div>

        <Button type="submit" className="w-full" isLoading={isLoading}>
          Sign in
        </Button>
      </form>
    </div>
  );
}
