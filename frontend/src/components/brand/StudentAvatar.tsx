/**
 * Simple flat illustrated student avatar SVGs matching the SmartAttend mockups.
 * Deterministic appearance derived from student name / seed.
 */
interface StudentAvatarProps {
  seed: string;
  size?: number;
  className?: string;
}

const SKIN_TONES = ['#F4C29F', '#D9A077', '#8D5A3B', '#E5B28A', '#C68A5E', '#A8704B'];
const SHIRT_COLORS = ['#2743D6', '#FFD23F', '#8DA2F5', '#2743D6', '#FFD23F', '#8DA2F5'];
const HAIR_STYLES: Array<'cap' | 'bun' | 'bob' | 'short'> = ['cap', 'bun', 'bob', 'short'];

function hashSeed(str: string): number {
  let h = 0;
  for (let i = 0; i < str.length; i++) {
    h = (h * 31 + str.charCodeAt(i)) >>> 0;
  }
  return h;
}

export function StudentAvatar({ seed, size = 76, className = '' }: StudentAvatarProps) {
  const h = hashSeed(seed || 'student');
  const skin = SKIN_TONES[h % SKIN_TONES.length];
  const shirt = SHIRT_COLORS[h % SHIRT_COLORS.length];
  const hair = HAIR_STYLES[h % HAIR_STYLES.length];
  const ink = '#1D1B2F';

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      {/* Bun hair behind head */}
      {hair === 'bun' && (
        <circle cx="50" cy="18" r="11" fill={ink} />
      )}

      {/* Bob hair behind head */}
      {hair === 'bob' && (
        <path
          d="M25 46C25 27 36 16 50 16C64 16 75 27 75 46V58C75 60 72 62 69 62H31C28 62 25 60 25 58V46Z"
          fill={ink}
        />
      )}

      {/* Shoulders / Shirt */}
      <path
        d="M18 92C20 71 33 61 50 61C67 61 80 71 82 92H18Z"
        fill={shirt}
        stroke={ink}
        strokeWidth="4"
        strokeLinejoin="round"
      />

      {/* Neck / collar line */}
      <path
        d="M41 62C43 66 57 66 59 62"
        stroke={ink}
        strokeWidth="3.5"
        strokeLinecap="round"
      />

      {/* Ears */}
      <circle cx="29" cy="44" r="5" fill={skin} stroke={ink} strokeWidth="3.5" />
      <circle cx="71" cy="44" r="5" fill={skin} stroke={ink} strokeWidth="3.5" />

      {/* Face */}
      <circle cx="50" cy="42" r="20" fill={skin} stroke={ink} strokeWidth="4" />

      {/* Front Hair */}
      {hair === 'cap' && (
        <path
          d="M30 40C30 26 39 18 50 18C61 18 70 26 70 40C65 34 58 32 50 32C42 32 35 34 30 40Z"
          fill={ink}
        />
      )}
      {hair === 'bun' && (
        <path
          d="M30 39C31 27 40 21 50 21C60 21 69 27 70 39C64 34 56 32 50 32C44 32 36 34 30 39Z"
          fill={ink}
        />
      )}
      {hair === 'bob' && (
        <path
          d="M30 40C30 27 39 20 50 20C61 20 70 27 70 40C64 35 57 34 50 34C43 34 36 35 30 40Z"
          fill={ink}
        />
      )}
      {hair === 'short' && (
        <path
          d="M30 38C30 24 39 18 51 18C63 18 70 25 70 38C66 32 58 29 50 29C42 29 34 32 30 38Z"
          fill={ink}
        />
      )}

      {/* Eyes */}
      <circle cx="43" cy="42" r="2.8" fill={ink} />
      <circle cx="57" cy="42" r="2.8" fill={ink} />

      {/* Friendly smile */}
      <path
        d="M42 50C45 55 55 55 58 50"
        stroke={ink}
        strokeWidth="3.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

/** Dashed desk placeholder for "Not seen" students matching the Teacher mockup. */
export function NotSeenPlaceholder({ size = 76 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M27 80V48C27 33 37 24 50 24C63 24 73 33 73 48V80"
        stroke="currentColor"
        strokeWidth="4.5"
        strokeDasharray="8 7"
        strokeLinecap="round"
        className="text-ink"
      />
    </svg>
  );
}
