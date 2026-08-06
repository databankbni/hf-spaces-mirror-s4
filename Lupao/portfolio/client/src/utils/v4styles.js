export const page = {
  wrap: { maxWidth: 1080, margin: '0 auto', padding: '0 1.5rem' },
  wrapNarrow: { maxWidth: 780, margin: '0 auto', padding: '0 1.5rem' },
  wrapXNarrow: { maxWidth: 620, margin: '0 auto', padding: '0 1.5rem' },
  hero: { padding: '3rem 0 0' },
};

export const text = {
  eyebrow: {
    fontFamily: 'var(--mono)',
    fontSize: 9.5,
    letterSpacing: '.17em',
    textTransform: 'uppercase',
    color: 'var(--accent)',
    display: 'flex',
    alignItems: 'center',
    gap: 7,
    marginBottom: '.55rem',
  },
  h1: {
    fontFamily: 'var(--serif)',
    fontStyle: 'italic',
    fontSize: 'clamp(2.2rem,4vw,3.8rem)',
    color: 'var(--text)',
    lineHeight: 0.95,
    letterSpacing: '-.03em',
    marginBottom: '.55rem',
  },
  sub: { fontSize: 13.5, color: 'var(--text2)', lineHeight: 1.75 },
  mono: { fontFamily: 'var(--mono)', fontSize: 10, color: 'var(--text3)', letterSpacing: '.04em' },
};

export const card = {
  base: {
    background: 'var(--bg1)',
    border: '1px solid var(--border)',
    borderRadius: 'var(--r4)',
    padding: '1.5rem',
    transition: 'all .3s var(--ease)',
    position: 'relative',
    overflow: 'hidden',
  },
  hover: { borderColor: 'var(--border-a)', transform: 'translateY(-4px)', boxShadow: '0 14px 40px rgba(0,0,0,.45)' },
};

export const btn = {
  solid: {
    padding: '9px 20px',
    borderRadius: 'var(--r)',
    background: 'var(--accent)',
    color: '#fff',
    fontSize: 13,
    fontWeight: 600,
    border: 'none',
    cursor: 'none',
    transition: 'all .22s',
    fontFamily: 'var(--sans)',
  },
  outline: {
    padding: '9px 20px',
    borderRadius: 'var(--r)',
    background: 'transparent',
    color: 'var(--text2)',
    fontSize: 13,
    border: '1px solid var(--border2)',
    cursor: 'none',
    transition: 'all .22s',
    fontFamily: 'var(--sans)',
  },
  ghost: {
    padding: '10px 22px',
    borderRadius: 'var(--r)',
    background: 'rgba(255,255,255,.05)',
    color: 'rgba(255,255,255,.7)',
    fontSize: 13,
    border: '1px solid rgba(255,255,255,.13)',
    cursor: 'none',
    transition: 'all .25s',
    fontFamily: 'var(--sans)',
  },
};

export const tag = (color = 'accent') => ({
  fontFamily: 'var(--mono)',
  fontSize: 9,
  letterSpacing: '.15em',
  textTransform: 'uppercase',
  color: `var(--${color})`,
  padding: '2px 7px',
  borderRadius: 4,
  display: 'inline-block',
});

export const inp = {
  width: '100%',
  background: 'var(--bg1)',
  border: '1px solid var(--border2)',
  borderRadius: 7,
  padding: '9px 13px',
  fontSize: 13,
  color: 'var(--text)',
  fontFamily: 'var(--sans)',
  outline: 'none',
  transition: 'all .2s',
};
