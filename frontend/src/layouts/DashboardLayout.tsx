import { Outlet, NavLink, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import {
  BarChart3,
  BookOpen,
  Building2,
  CalendarDays,
  ClipboardList,
  Home,
  KeyRound,
  LogOut,
  ScanFace,
  Users,
} from 'lucide-react';
import { ThemeToggle } from '../components/ui/ThemeToggle';

interface NavItem {
  name: string;
  href: string;
  icon: React.ReactNode;
  end?: boolean;
}

export function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const getNavItems = (): NavItem[] => {
    if (!user) return [];
    switch (user.role) {
      case 'primary_admin':
        return [
          { name: 'Home', href: '/admin', icon: <Home className="w-5 h-5" />, end: true },
          { name: 'Depts', href: '/admin/departments', icon: <Building2 className="w-5 h-5" /> },
          { name: 'HODs', href: '/admin/hods', icon: <Users className="w-5 h-5" /> },
          { name: 'Reports', href: '/admin/analytics', icon: <BarChart3 className="w-5 h-5" /> },
        ];
      case 'hod':
        return [
          { name: 'Home', href: '/hod', icon: <Home className="w-5 h-5" />, end: true },
          { name: 'Teachers', href: '/hod/teachers', icon: <BookOpen className="w-5 h-5" /> },
          { name: 'Students', href: '/hod/students', icon: <Users className="w-5 h-5" /> },
          { name: 'Reports', href: '/hod/analytics', icon: <BarChart3 className="w-5 h-5" /> },
        ];
      case 'teacher':
        return [
          { name: 'Home', href: '/teacher', icon: <Home className="w-5 h-5" />, end: true },
          { name: 'Register', href: '/teacher/attendance', icon: <ClipboardList className="w-5 h-5" /> },
          { name: 'Reports', href: '/teacher/analytics', icon: <BarChart3 className="w-5 h-5" /> },
        ];
      case 'student':
        return [
          { name: 'Home', href: '/student', icon: <Home className="w-5 h-5" />, end: true },
          { name: 'History', href: '/student/attendance', icon: <CalendarDays className="w-5 h-5" /> },
          { name: 'My face', href: '/student/face-registration', icon: <ScanFace className="w-5 h-5" /> },
        ];
      default:
        return [];
    }
  };

  const navItems = getNavItems();
  const roleLabel = user?.role ? user.role.replace('_', ' ') : '';

  return (
    <div className="min-h-[100dvh] bg-[var(--bg)] flex flex-col md:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-60 shrink-0 flex-col bg-surface border-r-2 border-border-ink hide-on-print">
        <div className="px-5 py-5 border-b-2 border-line">
          <Link to="/" className="font-display text-2xl text-ink whitespace-nowrap">
            SmartAttend
          </Link>
        </div>
        <nav className="flex-1 p-3 space-y-2" aria-label="Main navigation">
          {navItems.map((item) => (
            <NavLink
              key={item.href}
              to={item.href}
              end={item.end}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-2.5 min-h-[44px] rounded-[12px] text-sm font-extrabold whitespace-nowrap border-2 transition-colors ${
                  isActive
                    ? 'bg-yellow text-[var(--ink)] border-[var(--ink)]'
                    : 'bg-transparent text-ink border-transparent hover:bg-surface-alt'
                }`
              }
            >
              {item.icon}
              <span>{item.name}</span>
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t-2 border-line space-y-3">
          <div className="min-w-0">
            <p className="text-sm font-extrabold text-ink truncate">{user?.full_name || user?.email}</p>
            <p className="text-xs font-semibold text-muted capitalize truncate">
              {user?.department_name ? `${user.department_name} · ${roleLabel}` : roleLabel}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <NavLink
              to="/change-password"
              className="flex-1 min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink text-xs font-extrabold flex items-center justify-center gap-1.5 hover:bg-surface-alt whitespace-nowrap"
              title="Change password"
            >
              <KeyRound className="w-4 h-4 shrink-0" />
              <span>Password</span>
            </NavLink>
            <button
              type="button"
              onClick={handleLogout}
              className="min-w-[44px] min-h-[44px] rounded-[12px] border-2 border-danger bg-surface-danger text-danger flex items-center justify-center hover:opacity-85 cursor-pointer"
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar (mobile header + desktop controls) */}
        <header className="px-4 sm:px-6 py-3 flex items-center justify-between gap-3 border-b-2 border-line bg-[var(--bg)] hide-on-print">
          <div className="flex items-center gap-3 min-w-0">
            <Link to="/" className="md:hidden font-display text-xl text-ink whitespace-nowrap">
              SmartAttend
            </Link>
            {user?.department_name && (
              <span className="hidden sm:inline-flex px-3 py-1 rounded-full bg-surface border-2 border-border-ink text-xs font-extrabold text-ink whitespace-nowrap">
                {user.department_name}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <ThemeToggle />
            <NavLink
              to="/change-password"
              className="md:hidden min-w-[44px] min-h-[44px] rounded-[12px] border-2 border-border-ink bg-surface text-ink flex items-center justify-center hover:bg-surface-alt"
              aria-label="Change password"
            >
              <KeyRound className="w-5 h-5" />
            </NavLink>
            <button
              type="button"
              onClick={handleLogout}
              className="md:hidden min-w-[44px] min-h-[44px] rounded-[12px] border-2 border-danger bg-surface-danger text-danger flex items-center justify-center cursor-pointer"
              aria-label="Sign out"
            >
              <LogOut className="w-5 h-5" />
            </button>
          </div>
        </header>

        <main className="flex-1 pb-24 md:pb-10 pt-5 px-4 sm:px-6">
          <div className="max-w-6xl mx-auto">
            <Outlet />
          </div>
        </main>

        {/* Mobile Bottom Navigation (matches Student mockup) */}
        <nav
          className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-[var(--bg)] border-t-2 border-border-ink px-3 py-2 flex items-center justify-around gap-2 hide-on-print"
          aria-label="Mobile navigation"
        >
          {navItems.map((item) => (
            <NavLink
              key={item.href}
              to={item.href}
              end={item.end}
              className={({ isActive }) =>
                `flex-1 min-h-[44px] px-2 py-2 rounded-[12px] border-2 text-sm font-extrabold whitespace-nowrap flex items-center justify-center transition-colors ${
                  isActive
                    ? 'btn-primary-solid'
                    : 'bg-surface text-ink border-border-ink hover:bg-surface-alt'
                }`
              }
            >
              {item.name}
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  );
}
