// ═════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

export default function Experience() {
  usePageTheme('experience');
  const containerRef = useRef(null);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/site-settings')
      .then(({ data }) => {
        const exp = (data.settings.experience || []).slice().sort((a, b) => (a.order || 0) - (b.order || 0));
        setItems(exp);
      })
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[800px] px-6 pt-14">
        <div className="rv eyebrow">Career</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4vw,3.8rem)', lineHeight: 0.95 }}>Experience</h1>
        <p className="rv text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          Research roles, development work, and academic positions.
        </p>
      </div>

      <div className="mx-auto max-w-[640px] px-6 py-10">
        {!loading && items.length === 0 && (
          <p className="rv text-sm" style={{ color: 'var(--text2)' }}>No experience entries yet.</p>
        )}

        <div className="relative pl-7">
          <div
            className="absolute bottom-0 left-0 top-2 w-px"
            style={{ background: 'linear-gradient(to bottom, var(--accent), transparent)' }}
          />
          {items.map((item, i) => (
            <div key={i} className="rv relative pb-9" style={{ animationDelay: `${i * 60}ms` }}>
              <div
                className="absolute -left-[2.1rem] top-[5px] h-2.5 w-2.5 rounded-full"
                style={{ background: 'var(--accent)', border: '2px solid var(--bg)', boxShadow: '0 0 0 3px var(--glow)' }}
              />
              <div className="mb-1 font-mono text-[10px]" style={{ color: 'var(--text3)' }}>{item.dateRange}</div>
              <div className="heading-display mb-0.5 text-[1rem]">{item.title}</div>
              <div className="mb-1.5 text-[12.5px]" style={{ color: 'var(--accent)' }}>{item.company}</div>
              <div className="text-[13px] leading-[1.7]" style={{ color: 'var(--text2)' }}>{item.description}</div>
              {(item.tags || []).length > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {item.tags.map((t) => (
                    <span key={t} className="tag-chip">{t}</span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
