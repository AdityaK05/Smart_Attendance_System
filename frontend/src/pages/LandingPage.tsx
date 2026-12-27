import { Link } from 'react-router-dom';
import { StudentAvatar } from '../components/brand/StudentAvatar';
import { PresentStamp } from '../components/brand/PresentStamp';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { useAuth } from '../hooks/useAuth';
import { usePageMeta } from '../hooks/usePageMeta';

const DEMO_STUDENTS = [
  'Asha',
  'Ravi',
  'Meera',
  'Arun',
  'Zoya',
  'Isha',
];

export function LandingPage() {
  const { user, isAuthenticated } = useAuth();

  usePageMeta({
    title: 'SmartAttend — One photo. Whole class marked.',
    description:
      'Your teacher scans the room, checks the list and saves. You see the result on your phone.',
    noIndex: false,
    canonicalPath: '/',
  });

  const getRegisterPath = () => {
    if (!isAuthenticated || !user) return '/login';
    if (user.role === 'primary_admin') return '/admin';
    if (user.role === 'hod') return '/hod';
    if (user.role === 'teacher') return '/teacher/attendance';
    return '/student';
  };

  return (
    <div className="min-h-[100svh] bg-[var(--bg)] text-ink flex flex-col">
      {/* Top Bar */}
      <header className="app-container py-6 flex items-center justify-between gap-4">
        <Link to="/" className="font-display text-2xl sm:text-3xl text-ink whitespace-nowrap">
          SmartAttend
        </Link>
        <div className="flex items-center gap-3">
          <ThemeToggle />
          <Link
            to={isAuthenticated ? getRegisterPath() : '/login'}
            className="inline-flex items-center justify-center min-h-[44px] px-5 py-2 rounded-[12px] border-2 border-border-ink bg-surface text-ink text-sm font-extrabold whitespace-nowrap hover:bg-surface-alt"
          >
            {isAuthenticated ? 'Open portal' : 'Sign in'}
          </Link>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero matching mockup 1 */}
        <section className="app-container pt-6 pb-12 sm:pt-12 sm:pb-16 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          <div className="lg:col-span-6 space-y-6">
            <h1 className="font-display text-5xl sm:text-6xl lg:text-[64px] leading-[1.03] text-ink">
              One photo.
              <br />
              Whole class
              <br />
              marked.
            </h1>
            <p className="text-lg sm:text-xl font-semibold text-muted max-w-md leading-relaxed">
              Your teacher scans the room, checks the list and saves. You see the result on your phone.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                to={getRegisterPath()}
                className="btn-primary-solid inline-flex items-center justify-center min-h-[48px] px-6 py-3 rounded-[12px] text-sm sm:text-base font-extrabold whitespace-nowrap"
              >
                Open my register
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center justify-center min-h-[48px] px-6 py-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink text-sm sm:text-base font-extrabold whitespace-nowrap hover:bg-surface-alt"
              >
                How it works
              </a>
            </div>
          </div>

          {/* Class photo illustration */}
          <div className="lg:col-span-6">
            <div
              className="relative bg-blue border-2 border-[var(--ink)] rounded-[18px] p-4 sm:p-5"
              role="img"
              aria-label="Illustration of a class photo showing six students with one marked Present"
            >
              <div className="grid grid-cols-3 gap-3 sm:gap-4">
                {DEMO_STUDENTS.map((name, idx) => (
                  <div
                    key={name}
                    className="relative bg-[var(--white)] border-2 border-[var(--ink)] rounded-[14px] aspect-square flex items-center justify-center p-2"
                  >
                    <StudentAvatar seed={name} size={92} className="w-full h-full max-w-[96px] max-h-[96px]" />
                    {idx === 0 && (
                      <div className="absolute -bottom-3 -right-5 sm:-right-7 z-10 pointer-events-none">
                        <PresentStamp label="Present" animate />
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Three plain-text steps matching mockup 1 */}
        <section id="how-it-works" className="app-container py-8 sm:py-10">
          <div className="border-t-2 border-[var(--ink)] pt-8 grid grid-cols-1 md:grid-cols-3 gap-8">
            <div className="space-y-1.5">
              <h2 className="font-body text-lg font-extrabold text-ink">Add your face</h2>
              <p className="text-base font-semibold text-muted">
                Once, and only with your permission.
              </p>
            </div>
            <div className="space-y-1.5">
              <h2 className="font-body text-lg font-extrabold text-ink">Teacher takes a photo</h2>
              <p className="text-base font-semibold text-muted">
                Unclear faces are checked by hand.
              </p>
            </div>
            <div className="space-y-1.5">
              <h2 className="font-body text-lg font-extrabold text-ink">Spot a mistake?</h2>
              <p className="text-base font-semibold text-muted">
                Raise it from your phone.
              </p>
            </div>
          </div>
        </section>

        {/* Privacy section */}
        <section id="privacy" className="app-container py-10 sm:py-14">
          <div className="border-t-2 border-line pt-8 grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
            <div className="md:col-span-4">
              <h2 className="font-display text-3xl text-ink">Privacy first</h2>
            </div>
            <div className="md:col-span-8 space-y-3 text-base font-semibold text-muted leading-relaxed">
              <p>
                Classroom photos are analyzed in memory and discarded right away. Only mathematical
                face vectors are stored, and never shared outside your college.
              </p>
              <p>
                Enrolment is optional. Students who prefer not to use face recognition can opt out
                or delete their face data at any time and be marked manually by their teacher.
              </p>
            </div>
          </div>
        </section>
      </main>

      <footer className="app-container py-8 border-t-2 border-line flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-sm font-semibold text-muted">
        <span>SmartAttend — College attendance made simple.</span>
        <Link to="/login" className="text-ink font-extrabold hover:underline">
          Sign in to your account
        </Link>
      </footer>
    </div>
  );
}
