interface PresentStampProps {
  label?: string;
  animate?: boolean;
  className?: string;
}

export function PresentStamp({ label = 'Present', animate = false, className = '' }: PresentStampProps) {
  return (
    <span className={`present-stamp ${animate ? 'animate-stamp' : ''} ${className}`}>
      {label}
    </span>
  );
}
