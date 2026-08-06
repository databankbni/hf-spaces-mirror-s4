const tokens = {
  navy:    '#0D1B2A',
  navy2:   '#132236',
  navy3:   '#1A2D44',
  navy4:   '#243660',
  gold:    '#C9A84C',
  gold2:   '#E8C56A',
  jade:    '#00EEB8',
  text:    '#E8EDF2',
  muted:   '#8A9BB0',
  border:  '#2A3F58',
  radius:  '10px',

  card: {
    background: '#132236',
    border: '1px solid #2A3F58',
    borderRadius: '10px',
    padding: '16px',
  },

  cardHover: {
    borderColor: '#C9A84C',
    transform: 'translateY(-2px)',
  },

  btnGold: {
    background: '#C9A84C',
    color: '#0D1B2A',
    border: 'none',
    borderRadius: '8px',
    padding: '9px 18px',
    fontWeight: 600,
    fontSize: '13px',
    cursor: 'pointer',
  },

  btnOutline: {
    background: 'transparent',
    color: '#E8EDF2',
    border: '1px solid #2A3F58',
    borderRadius: '8px',
    padding: '9px 18px',
    fontWeight: 500,
    fontSize: '13px',
    cursor: 'pointer',
  },

  tag: {
    jade:   { background: 'rgba(0,238,184,0.12)',  color: '#00EEB8' },
    gold:   { background: 'rgba(201,168,76,0.12)', color: '#C9A84C' },
    blue:   { background: 'rgba(56,150,255,0.12)', color: '#3896ff' },
    muted:  { background: '#1A2D44',               color: '#8A9BB0' },
  },
};

export default tokens;
