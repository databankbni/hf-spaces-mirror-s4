import React from 'react';

/**
 * StyledButton – premium gradient button following the Deep Space Noir + Antique Gold theme.
 * Uses CSS custom properties defined in portfolio.css for colors.
 */
export default function StyledButton({ children, className = '', type = 'button', disabled = false, onClick }) {
  const baseClasses =
    'inline-flex items-center justify-center gap-2 px-4 py-2 rounded transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed';
  const style = {
    background: 'linear-gradient(to right, var(--jade), var(--gold))',
    color: 'var(--text)',
    border: '1px solid var(--border)'
  };
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className={`${baseClasses} ${className}`}
      style={style}
    >
      {children}
    </button>
  );
}
