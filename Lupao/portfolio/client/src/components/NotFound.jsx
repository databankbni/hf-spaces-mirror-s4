import { Link } from 'react-router-dom';
export default function NotFound() {
  return (
    <div style={{ display:'flex', flexDirection:'column', alignItems:'center',
      justifyContent:'center', height:'100%', gap:16, padding:40 }}>
      <div style={{ fontSize:64 }}>🔭</div>
      <div style={{ fontSize:22, fontWeight:700, color:'var(--text)' }}>404 — Page Not Found</div>
      <div style={{ fontSize:13, color:'var(--muted)' }}>This route doesn't exist in the universe.</div>
      <Link to="/">
        <button style={{ background:'var(--gold)', color:'var(--navy)', border:'none',
          borderRadius:8, padding:'9px 18px', fontWeight:600, fontSize:13, cursor:'pointer' }}>
          ← Back to Home
        </button>
      </Link>
    </div>
  );
}
