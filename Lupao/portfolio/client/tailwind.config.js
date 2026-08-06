/* eslint-env node */
/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy:  { DEFAULT:'#0D1B2A', 2:'#132236', 3:'#1A2D44', 4:'#243660' },
        gold:  { DEFAULT:'#C9A84C', light:'#E8C56A' },
        jade:  { DEFAULT:'#00EEB8' },
        border:{ DEFAULT:'#2A3F58' },
      },
      fontFamily: {
        sans: ['Inter','system-ui','sans-serif'],
        mono: ['Fira Code','monospace'],
      },
      borderRadius: { card:'10px' },
      animation: {
        pulse2: 'pulse 2s infinite',
        fadeUp: 'fadeUp 0.4s ease forwards',
      },
      keyframes: {
        fadeUp: { from:{opacity:'0',transform:'translateY(12px)'}, to:{opacity:'1',transform:'none'} },
      },
    },
  },
  plugins: [],
};
