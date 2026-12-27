import React from 'react';

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

export function Input({ label, error, className = '', id, ...props }: InputProps) {
  const inputId = id || label.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  const errorId = `${inputId}-error`;

  return (
    <div className={`flex flex-col gap-1.5 ${className}`}>
      <label htmlFor={inputId} className="text-sm font-extrabold text-ink">
        {label}
      </label>
      <input
        id={inputId}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        className={`min-h-[44px] px-3.5 py-2.5 rounded-[12px] border-2 bg-surface text-ink font-semibold placeholder:text-muted disabled:opacity-60 ${
          error ? 'border-danger' : 'border-border-ink'
        }`}
        {...props}
      />
      {error && (
        <span id={errorId} role="alert" className="text-xs font-extrabold text-danger">
          {error}
        </span>
      )}
    </div>
  );
}
