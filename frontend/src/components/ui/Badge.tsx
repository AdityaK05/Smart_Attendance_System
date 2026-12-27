import React from 'react';

interface BadgeProps {
  children: React.ReactNode;
  variant?: 'success' | 'warning' | 'danger' | 'info' | 'default';
  className?: string;
}

export function Badge({ children, variant = 'default', className = '' }: BadgeProps) {
  const variants = {
    success: 'bg-surface-success text-success border-success',
    warning: 'bg-surface-check text-ink border-border-ink',
    danger: 'bg-surface-danger text-danger border-danger',
    info: 'bg-surface-alt text-blue border-blue',
    default: 'bg-surface-alt text-ink border-line',
  };

  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap px-3 py-1 rounded-full text-xs font-extrabold border-2 ${variants[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
