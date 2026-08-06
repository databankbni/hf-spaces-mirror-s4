import { createContext, useContext, useEffect, useState } from 'react';

const ThemeCtx = createContext({ theme:'dark', toggle:()=>{} });
export const useTheme = () => useContext(ThemeCtx);

export default function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('bl-theme') || 'dark');

  useEffect(() => {
    document.documentElement.classList.remove('dark','light');
    document.documentElement.classList.add(theme);
    localStorage.setItem('bl-theme', theme);
  }, [theme]);

  const toggle = () => setTheme(t => t === 'dark' ? 'light' : 'dark');

  return (
    <ThemeCtx.Provider value={{ theme, toggle }}>
      {children}
    </ThemeCtx.Provider>
  );
}
