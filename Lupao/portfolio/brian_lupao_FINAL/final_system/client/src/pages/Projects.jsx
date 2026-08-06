// ═════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

export default function Projects() {
  usePageTheme('projects');
  const containerRef = useRef(null);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/projects')
      .then(({ data }) => setProjects(data.projects || []))
      .catch(() => setProjects([]))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading, projects]);

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[1100px] px-6 pt-14">
        <div className="rv eyebrow">Work</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4.5vw,4rem)', lineHeight: 0.95 }}>
          Prototypes &amp;<br />Projects
        </h1>
        <p className="rv max-w-[480px] text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          Platforms, research tools, and software I've designed, built, and shipped. Each one made to show — not just store.
        </p>
      </div>

      <div className="mx-auto grid max-w-[1100px] grid-cols-1 gap-3 px-6 py-10 sm:grid-cols-2 lg:grid-cols-3">
        {loading &&
          Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="animate-pulse rounded-3xl p-6" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
              <div className="mb-4 h-10 w-10 rounded-lg" style={{ background: 'var(--bg2)' }} />
              <div className="mb-2 h-4 w-3/4 rounded" style={{ background: 'var(--bg2)' }} />
              <div className="h-2 w-full rounded" style={{ background: 'var(--bg2)' }} />
            </div>
          ))}

        {!loading && projects.length === 0 && (
          <div className="col-span-full py-16 text-center">
            <div className="mb-2 font-serif text-2xl italic" style={{ color: 'var(--text)' }}>No projects published yet.</div>
            <p className="text-sm" style={{ color: 'var(--text2)' }}>Check back soon — or sign in to add one.</p>
          </div>
        )}

        {!loading &&
          projects.map((p) => (
            <a
              key={p._id}
              href={p.link || '#'}
              target={p.link ? '_blank' : undefined}
              rel="noreferrer"
              className="group relative block overflow-hidden rounded-3xl p-6 no-underline transition-all hover:-translate-y-1"
              style={{
                background: 'var(--bg1)',
                border: `1px solid ${p.featured ? 'var(--border-a)' : 'var(--border)'}`,
                ...(p.featured ? { backgroundImage: 'linear-gradient(135deg, var(--bg1) 0%, var(--bg2) 100%)' } : {}),
              }}
            >
              <div
                className="pointer-events-none absolute inset-0 opacity-0 transition-opacity group-hover:opacity-100"
                style={{ background: 'radial-gradient(circle at 80% 0%, var(--glow), transparent 55%)' }}
              />
              <div className="mb-4 flex items-start justify-between">
                <div className="flex h-[42px] w-[42px] items-center justify-center rounded-[10px] border text-[18px]" style={{ background: 'var(--glow)', borderColor: 'var(--border-a)' }}>
                  {p.icon || '🛠️'}
                </div>
                <div className="flex h-7 w-7 items-center justify-center rounded-full border text-[12px] transition-all group-hover:rotate-[-45deg]" style={{ borderColor: 'var(--border2)', color: 'var(--text3)' }}>
                  ↗
                </div>
              </div>
              {p.label && (
                <span className="mb-2.5 block font-mono text-[9px] uppercase tracking-[0.14em]" style={{ color: 'var(--accent)' }}>{p.label}</span>
              )}
              <h3 className="mb-1.5 font-serif text-[1.1rem] italic" style={{ color: 'var(--text)' }}>{p.title}</h3>
              <p className="mb-3.5 text-[12.5px] leading-[1.65]" style={{ color: 'var(--text2)' }}>{p.description}</p>
              <div className="flex flex-wrap gap-1">
                {(p.tags || []).map((t) => (
                  <span key={t} className="tag-chip">{t}</span>
                ))}
              </div>
            </a>
          ))}
      </div>
    </div>
  );
}
