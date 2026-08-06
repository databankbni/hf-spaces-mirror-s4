// ═════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import AnimatedCounter from '../components/AnimatedCounter';

// Slide theme → eyebrow tag colour + ambient orb colour.
// Maps to the `theme` enum on heroSlides in SiteSettings.
const SLIDE_THEME = {
  amber: { color: '#e8a838', border: 'rgba(232,168,56,.28)', bg: 'rgba(232,168,56,.07)', orb: 'rgba(232,168,56,.22)', grad: '150deg,#0d0a04 0%,#1a1205 40%,#0a0a06 100%' },
  indigo: { color: '#a5b4fc', border: 'rgba(99,102,241,.28)', bg: 'rgba(99,102,241,.07)', orb: 'rgba(99,102,241,.2)', grad: '150deg,#060810 0%,#090f1f 40%,#040608 100%' },
  green: { color: '#6ee7b7', border: 'rgba(52,211,153,.25)', bg: 'rgba(52,211,153,.07)', orb: 'rgba(52,211,153,.18)', grad: '150deg,#060a06 0%,#0a120a 40%,#060808 100%' },
  violet: { color: '#c4b5fd', border: 'rgba(167,139,250,.28)', bg: 'rgba(167,139,250,.07)', orb: 'rgba(167,139,250,.2)', grad: '150deg,#0a0610 0%,#120a1f 40%,#080608 100%' },
};

const SLIDE_DURATION = 5500;

const CATEGORY_EMOJI = {
  Research: '📊',
  Technology: '⚙️',
  Development: '🛠️',
  Academia: '📚',
  Opinion: '🌍',
};

const NOW_BADGE_COLOR = {
  green: 'var(--green)',
  amber: 'var(--amber)',
  blue: 'var(--blue)',
  rose: '#fb7185',
};

export default function Home() {
  usePageTheme('home');
  const containerRef = useRef(null);

  const [settings, setSettings] = useState(null);
  const [posts, setPosts] = useState([]);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);

  const [slide, setSlide] = useState(0);
  const [progressKey, setProgressKey] = useState(0); // forces progress-bar restart
  const timerRef = useRef(null);

  useEffect(() => {
    (async () => {
      try {
        const [settingsRes, postsRes, projectsRes] = await Promise.all([
          api.get('/site-settings'),
          api.get('/posts', { params: { status: 'published', limit: 3 } }),
          api.get('/projects'),
        ]);
        setSettings(settingsRes.data.settings);
        setPosts(postsRes.data.posts || []);
        setProjects((projectsRes.data.projects || []).slice(0, 3));
      } catch {
        // leave empty states to render
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  useReveal(containerRef, [loading]);

  const slides = settings?.heroSlides?.length ? settings.heroSlides : [];
  const total = slides.length;
  const stats = settings?.stats || { papers: 0, projects: 0, articles: 0, years: 0 };
  const nowBuilding = settings?.now?.building || [];

  // Autoplay
  useEffect(() => {
    if (total < 2) return;
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => {
      setSlide((s) => (s + 1) % total);
      setProgressKey((k) => k + 1);
    }, SLIDE_DURATION);
    return () => clearTimeout(timerRef.current);
  }, [slide, total]);

  const goSlide = (i) => {
    setSlide(((i % total) + total) % total);
    setProgressKey((k) => k + 1);
  };

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      {/* ── CINEMATIC HERO SLIDER ── */}
      {total > 0 && (
        <div className="relative w-full overflow-hidden" style={{ height: 'calc(100vh - 58px)', minHeight: '580px', background: '#000' }}>
          {slides.map((s, i) => {
            const theme = SLIDE_THEME[s.theme] || SLIDE_THEME.amber;
            const isActive = i === slide;
            return (
              <div
                key={i}
                className="absolute inset-0 transition-opacity duration-700"
                style={{ opacity: isActive ? 1 : 0, pointerEvents: isActive ? 'auto' : 'none' }}
              >
                {/* Background gradient + ambient orb */}
                <div className="absolute inset-0" style={{ background: `linear-gradient(${theme.grad})` }}>
                  <div
                    className="absolute -top-40 -right-32 h-[640px] w-[640px] rounded-full blur-3xl"
                    style={{ background: `radial-gradient(circle, ${theme.orb} 0%, transparent 65%)` }}
                  />
                </div>
                {/* Scrim for text legibility */}
                <div
                  className="absolute inset-0"
                  style={{ background: 'linear-gradient(to right, rgba(8,7,6,.92) 40%, rgba(8,7,6,.2) 100%)' }}
                />

                {/* Content */}
                <div className="absolute inset-0 flex flex-col justify-end px-16 pb-20">
                  {s.tag && (
                    <div
                      className="mb-5 inline-flex items-center gap-2 self-start rounded-full border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.2em] transition-all duration-700"
                      style={{
                        color: theme.color,
                        borderColor: theme.border,
                        background: theme.bg,
                        opacity: isActive ? 1 : 0,
                        transform: isActive ? 'translateY(0)' : 'translateY(10px)',
                        transitionDelay: '0.2s',
                      }}
                    >
                      {s.tag}
                    </div>
                  )}
                  <h2
                    className="mb-5 font-serif italic text-white transition-all duration-700"
                    style={{
                      fontSize: 'clamp(3.2rem, 5.8vw, 6.2rem)',
                      lineHeight: 0.95,
                      letterSpacing: '-0.02em',
                      opacity: isActive ? 1 : 0,
                      transform: isActive ? 'translateY(0)' : 'translateY(22px)',
                      transitionDelay: '0.3s',
                    }}
                  >
                    {(s.titleLines || []).map((line, idx) => (
                      <span key={idx}>
                        {line}
                        <br />
                      </span>
                    ))}
                    {s.accentWord && <span style={{ color: theme.color }}>{s.accentWord}</span>}
                  </h2>
                  {s.subtitle && (
                    <p
                      className="mb-8 max-w-[460px] text-[15px] leading-[1.75] transition-all duration-700"
                      style={{
                        color: 'rgba(255,255,255,.58)',
                        opacity: isActive ? 1 : 0,
                        transform: isActive ? 'translateY(0)' : 'translateY(10px)',
                        transitionDelay: '0.44s',
                      }}
                    >
                      {s.subtitle}
                    </p>
                  )}
                  <div
                    className="flex gap-2.5 transition-all duration-700"
                    style={{
                      opacity: isActive ? 1 : 0,
                      transform: isActive ? 'translateY(0)' : 'translateY(8px)',
                      transitionDelay: '0.58s',
                    }}
                  >
                    {s.ctaLabel && (
                      <Link
                        to={s.ctaLink?.startsWith('/') ? s.ctaLink : `/${s.ctaLink || ''}`.replace('//', '/')}
                        className="rounded-md px-6 py-2.5 text-[13.5px] font-semibold text-black transition-all hover:-translate-y-0.5"
                        style={{ background: theme.color === '#e8a838' ? theme.color : 'var(--accent)' }}
                      >
                        {s.ctaLabel}
                      </Link>
                    )}
                    {s.secondaryCtaLabel && (
                      <Link
                        to={s.secondaryCtaLink?.startsWith('/') ? s.secondaryCtaLink : `/${s.secondaryCtaLink || ''}`.replace('//', '/')}
                        className="rounded-md border px-6 py-2.5 text-[13.5px] text-white/75 transition-all hover:bg-white/[0.09] hover:text-white"
                        style={{ background: 'rgba(255,255,255,.05)', borderColor: 'rgba(255,255,255,.14)' }}
                      >
                        {s.secondaryCtaLabel}
                      </Link>
                    )}
                  </div>
                </div>
              </div>
            );
          })}

          {/* Slide counter */}
          <div className="absolute bottom-11 right-16 z-10 font-mono text-[11px] tracking-wider text-white/25">
            <span className="text-white/65">{String(slide + 1).padStart(2, '0')}</span> / {String(total).padStart(2, '0')}
          </div>

          {/* Dots */}
          <div className="absolute bottom-11 left-16 z-10 flex items-center gap-1.5">
            {slides.map((_, i) => (
              <button
                key={i}
                onClick={() => goSlide(i)}
                className="h-1.5 rounded-full transition-all"
                style={{
                  width: i === slide ? '24px' : '6px',
                  borderRadius: i === slide ? '3px' : '50%',
                  background: i === slide ? 'rgba(255,255,255,.8)' : 'rgba(255,255,255,.22)',
                }}
              />
            ))}
          </div>

          {/* Prev / Next */}
          <div className="absolute right-7 top-1/2 z-10 flex -translate-y-1/2 flex-col gap-2">
            <button
              onClick={() => goSlide(slide - 1)}
              className="grid h-9 w-9 place-items-center rounded-full border text-[13px] text-white/60 backdrop-blur transition-all hover:bg-white/10 hover:text-white"
              style={{ background: 'rgba(0,0,0,.45)', borderColor: 'rgba(255,255,255,.14)' }}
            >
              ‹
            </button>
            <button
              onClick={() => goSlide(slide + 1)}
              className="grid h-9 w-9 place-items-center rounded-full border text-[13px] text-white/60 backdrop-blur transition-all hover:bg-white/10 hover:text-white"
              style={{ background: 'rgba(0,0,0,.45)', borderColor: 'rgba(255,255,255,.14)' }}
            >
              ›
            </button>
          </div>

          {/* Progress bar */}
          <div className="absolute bottom-0 left-0 right-0 z-10 h-0.5" style={{ background: 'rgba(255,255,255,.07)' }}>
            <div
              key={progressKey}
              className="h-full"
              style={{
                background: 'rgba(255,255,255,.38)',
                animation: `slideProgress ${SLIDE_DURATION}ms linear forwards`,
              }}
            />
          </div>
          <style>{`@keyframes slideProgress { from { width: 0% } to { width: 100% } }`}</style>
        </div>
      )}

      {/* ── BENTO ── */}
      <div className="mx-auto grid max-w-[1160px] grid-cols-12 gap-2.5 px-6 pt-8">
        {/* Stats */}
        <div className="rv col-span-12 grid grid-cols-4 gap-2.5">
          <StatCard value={stats.papers} label="Papers published" accent />
          <StatCard value={stats.projects} label="Projects shipped" />
          <StatCard value={stats.articles} label="Blog articles" accent />
          <StatCard value={stats.years} label="Years experience" />
        </div>

        {/* Work cards */}
        <div className="rv col-span-12 grid grid-cols-3 gap-2.5">
          {projects.length > 0
            ? projects.map((p) => <WorkCard key={p._id} project={p} />)
            : Array.from({ length: 3 }).map((_, i) => <WorkCardSkeleton key={i} />)}
        </div>

        {/* Now + Blog */}
        <div className="rv col-span-12 grid grid-cols-[260px_1fr] gap-2.5 pb-12">
          {/* Now */}
          <div className="surface rounded-[24px] p-6">
            <div className="mb-5 flex items-center justify-between">
              <span className="heading-display text-[0.95rem]">What I'm doing now</span>
              <div className="flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.14em]" style={{ color: 'var(--green)' }}>
                <span
                  className="h-1.5 w-1.5 rounded-full"
                  style={{ background: 'var(--green)', animation: 'lpulse 2s ease infinite' }}
                />
                Live
              </div>
            </div>
            {nowBuilding.length > 0 ? (
              nowBuilding.map((item, i) => (
                <div
                  key={i}
                  className="flex gap-2.5 py-2.5"
                  style={{ borderBottom: i < nowBuilding.length - 1 ? '1px solid var(--border)' : 'none' }}
                >
                  <div className="flex h-[30px] w-[30px] flex-shrink-0 items-center justify-center rounded-md text-[13px]" style={{ background: 'var(--bg2)', border: '1px solid var(--border)' }}>
                    {item.icon}
                  </div>
                  <div>
                    <div className="mb-px text-[12.5px] font-medium" style={{ color: 'var(--text)' }}>{item.title}</div>
                    <div className="text-[11px]" style={{ color: 'var(--text2)' }}>{item.description}</div>
                  </div>
                </div>
              ))
            ) : (
              <p className="text-[12px]" style={{ color: 'var(--text2)' }}>Nothing logged yet.</p>
            )}
            <Link to="/now" className="mt-4 inline-block font-mono text-[11px] no-underline" style={{ color: 'var(--accent)' }}>
              Full now page →
            </Link>
          </div>

          {/* Blog */}
          <div className="surface rounded-[24px] p-6">
            <div className="mb-5 flex items-center justify-between">
              <span className="heading-display text-[0.95rem]">Latest writing</span>
              <Link to="/blog" className="font-mono text-[11.5px] no-underline" style={{ color: 'var(--accent)' }}>
                All posts →
              </Link>
            </div>
            {posts.length > 0 ? (
              posts.map((p, i) => (
                <Link
                  key={p._id}
                  to={`/blog/${p.slug}`}
                  className="grid grid-cols-[1fr_auto] items-center gap-4 py-2.5 no-underline"
                  style={{ borderBottom: i < posts.length - 1 ? '1px solid var(--border)' : 'none' }}
                >
                  <div>
                    <span className="mb-1 block font-mono text-[9px] uppercase tracking-[0.14em]" style={{ color: 'var(--accent)' }}>
                      {p.category}
                    </span>
                    <h4 className="text-[13px] font-medium" style={{ color: 'var(--text)' }}>{p.title}</h4>
                    <div className="mt-1 font-mono text-[10px]" style={{ color: 'var(--text3)' }}>
                      {p.readTime} min read
                    </div>
                  </div>
                  <div className="text-[1.3rem]">{CATEGORY_EMOJI[p.category] || '📝'}</div>
                </Link>
              ))
            ) : (
              <p className="text-[12px]" style={{ color: 'var(--text2)' }}>No posts published yet.</p>
            )}
          </div>
        </div>
      </div>

      <footer className="flex items-center justify-between border-t px-7 py-6 font-mono text-[11.5px]" style={{ borderColor: 'rgba(255,255,255,.04)', color: 'var(--text3)' }}>
        <span>© {new Date().getFullYear()} Brian Lupao · Mutare, Zimbabwe</span>
        <span className="flex gap-4">
          <Link to="/blog" className="no-underline" style={{ color: 'var(--accent)' }}>Blog</Link>
          <Link to="/contact" className="no-underline" style={{ color: 'var(--accent)' }}>Contact</Link>
        </span>
      </footer>
    </div>
  );
}

function StatCard({ value, label, accent }) {
  return (
    <div className="surface relative overflow-hidden rounded-[18px] p-5">
      <div
        className="pointer-events-none absolute right-0 top-0 h-[70px] w-[70px] rounded-full"
        style={{ background: 'radial-gradient(circle, var(--glow), transparent 70%)' }}
      />
      <div className="mb-0.5 font-serif text-[2.2rem] italic" style={{ letterSpacing: '-0.03em', color: accent ? 'var(--accent)' : 'var(--text)' }}>
        <AnimatedCounter value={value} />
      </div>
      <div className="font-mono text-[9.5px] uppercase tracking-[0.14em]" style={{ color: 'var(--text3)' }}>{label}</div>
    </div>
  );
}

function WorkCard({ project }) {
  return (
    <Link
      to="/projects"
      className="group relative block overflow-hidden rounded-[24px] p-6 no-underline transition-all hover:-translate-y-1"
      style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}
    >
      <div
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity group-hover:opacity-100"
        style={{ background: 'radial-gradient(circle at 85% 5%, var(--glow), transparent 55%)' }}
      />
      <span className="mb-2.5 block font-mono text-[9px] uppercase tracking-[0.16em]" style={{ color: 'var(--accent)' }}>
        {project.label || (project.featured ? 'Featured' : 'Project')}
      </span>
      <h3 className="mb-1.5 font-serif text-[1.15rem] italic" style={{ color: 'var(--text)' }}>{project.title}</h3>
      <p className="mb-3.5 text-[12.5px] leading-[1.65]" style={{ color: 'var(--text2)' }}>{project.description}</p>
      <div className="flex items-center justify-between">
        <div className="flex flex-wrap gap-1">
          {(project.tags || []).slice(0, 3).map((t) => (
            <span key={t} className="tag-chip">{t}</span>
          ))}
        </div>
        <div
          className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full border text-[13px] transition-all group-hover:rotate-[-45deg]"
          style={{ borderColor: 'var(--border2)', color: 'var(--text3)' }}
        >
          ↗
        </div>
      </div>
    </Link>
  );
}

function WorkCardSkeleton() {
  return (
    <div className="animate-pulse rounded-[24px] p-6" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
      <div className="mb-3 h-2.5 w-24 rounded" style={{ background: 'var(--bg2)' }} />
      <div className="mb-2 h-4 w-3/4 rounded" style={{ background: 'var(--bg2)' }} />
      <div className="mb-1 h-2 w-full rounded" style={{ background: 'var(--bg2)' }} />
      <div className="h-2 w-2/3 rounded" style={{ background: 'var(--bg2)' }} />
    </div>
  );
}
