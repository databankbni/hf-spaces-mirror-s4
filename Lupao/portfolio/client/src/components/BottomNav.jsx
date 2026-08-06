import { NavLink } from 'react-router-dom';

const TABS = [
  { to:'/',         label:'Home',     icon:'⌂' },
  { to:'/projects', label:'Projects', icon:'⚡' },
  { to:'/blog',     label:'Blog',     icon:'✍' },
  { to:'/about',    label:'About',    icon:'◉' },
  { to:'/contact',  label:'Contact',  icon:'✉' },
];

export default function BottomNav() {
  return (
    <nav style={{
      position:'fixed', bottom:0, left:0, right:0,
      background:'var(--sidebar-bg)',
      borderTop:'1px solid var(--border)',
      display:'flex', justifyContent:'space-around',
      padding:'6px 0 10px', zIndex:100,
    }} className="flex md:hidden">
      {TABS.map(({ to, label, icon }) => (
        <NavLink key={to} to={to} end={to === '/'}
          style={({ isActive }) => ({
            display:'flex', flexDirection:'column', alignItems:'center',
            gap:2, fontSize:18, color: isActive ? 'var(--gold)' : 'var(--muted)',
            minWidth:48, textDecoration:'none',
          })}
        >
          {icon}
          <span style={{ fontSize:9, fontWeight:600 }}>{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
