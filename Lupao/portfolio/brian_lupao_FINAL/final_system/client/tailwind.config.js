/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        serif: ['Instrument Serif', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      colors: {
        bg: {
          DEFAULT: 'var(--bg)',
          1: 'var(--bg1)',
          2: 'var(--bg2)',
        },
        accent: {
          DEFAULT: 'var(--accent)',
          2: 'var(--accent2)',
          3: 'var(--accent3)',
        },
        text: {
          DEFAULT: 'var(--text)',
          2: 'var(--text2)',
          3: 'var(--text3)',
        },
      },
      animation: {
        pgIn: 'pgIn .38s cubic-bezier(.4,0,.2,1)',
        lpulse: 'lpulse 2s ease infinite',
        scrollx: 'scrollx 18s linear infinite',
        slideProgress: 'slideProgress 5500ms linear forwards',
      },
      keyframes: {
        pgIn: {
          from: { opacity: 0, transform: 'translateY(8px)' },
          to: { opacity: 1, transform: 'translateY(0)' },
        },
        lpulse: {
          '0%,100%': { boxShadow: '0 0 0 3px rgba(52,211,153,.18)' },
          '50%': { boxShadow: '0 0 0 7px rgba(52,211,153,.04)' },
        },
        scrollx: {
          '0%': { transform: 'translateX(0)' },
          '100%': { transform: 'translateX(-50%)' },
        },
        slideProgress: {
          from: { width: '0%' },
          to: { width: '100%' },
        },
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
};
