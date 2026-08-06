// ╔══════════════════════════════════════════════════════════════════════╗
// ║         ALL PAGES — Brian Lupao Portfolio  (FINAL)                  ║
// ║         client/src/pages/  — all 11 files complete                  ║
// ╠══════════════════════════════════════════════════════════════════════╣
// ║  HOW TO USE                                                          ║
// ║  1. Copy each section into the file named in its header              ║
// ║  2. Place every file in  client/src/pages/                           ║
// ║  3. Install missing deps (one-time):                                 ║
// ║        npm install react-markdown @emailjs/browser                   ║
// ╚══════════════════════════════════════════════════════════════════════╝

// TABLE OF CONTENTS
// ─────────────────────────────────────────────────────────────────────
//  01  Home.jsx        — cinematic slider, bento grid, now, blog strip
//  02  Blog.jsx        — featured, 3-col grid, numbered list, paginate
//  03  Article.jsx     — markdown render, TOC, reading bar, related
//  04  Projects.jsx    — responsive grid, skeletons, featured highlight
//  05  About.jsx       — bio, education, publications, awards
//  06  Experience.jsx  — animated timeline from SiteSettings
//  07  Now.jsx         — building / reading / learning with badges
//  08  Contact.jsx     — EmailJS + /api/bookings, contact details
//  09  SignIn.jsx      — useAuth().signin, redirect to /dashboard
//  10  SignUp.jsx      — useAuth().signup + auto signin
//  11  NotFound.jsx    — 404 fallback
// ─────────────────────────────────────────────────────────────────────



// ════════════════════════════════════════════════════════════════════
// 01  FILE: client/src/pages/Home.jsx
// ════════════════════════════════════════════════════════════════════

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


// ════════════════════════════════════════════════════════════════════
// 02  FILE: client/src/pages/Blog.jsx
// ════════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

const CATEGORIES = ['All', 'Research', 'Technology', 'Academia', 'Development', 'Opinion'];

const CATEGORY_EMOJI = {
  Research: '📊',
  Technology: '⚙️',
  Development: '🛠️',
  Academia: '📚',
  Opinion: '🌍',
};

function formatDate(d) {
  if (!d) return '—';
  return new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

export default function Blog() {
  usePageTheme('blog');
  const containerRef = useRef(null);

  const [posts, setPosts]       = useState([]);
  const [total, setTotal]       = useState(0);
  const [pages, setPages]       = useState(1);
  const [page, setPage]         = useState(1);
  const [category, setCategory] = useState('All');
  const [search, setSearch]     = useState('');
  const [loading, setLoading]   = useState(true);

  useEffect(() => {
    setLoading(true);
    const params = { status: 'published', page, limit: 9 };
    if (category !== 'All') params.category = category;
    if (search.trim()) params.search = search.trim();
    api
      .get('/posts', { params })
      .then(({ data }) => {
        setPosts(data.posts || []);
        setTotal(data.pagination?.total || 0);
        setPages(data.pagination?.pages || 1);
      })
      .catch(() => setPosts([]))
      .finally(() => setLoading(false));
  }, [category, page, search]);

  useReveal(containerRef, [loading, posts]);

  const featured = posts[0] || null;
  const gridPosts = posts.slice(1, 7);
  const listPosts = posts.slice(7);

  const handleCat = (cat) => { setCategory(cat); setPage(1); };

  return (
    <div ref={containerRef} className="page-enter" style={{ paddingTop: '58px', minHeight: '100vh' }}>
      <div className="mx-auto max-w-[1080px] px-6">

        {/* ── HEADER ── */}
        <div className="rv border-b py-12" style={{ borderColor: 'var(--border)' }}>
          <div className="mb-5 flex items-end justify-between gap-8">
            <h1
              className="heading-display"
              style={{ fontSize: 'clamp(2.6rem,4.5vw,4.2rem)', lineHeight: 0.9, letterSpacing: '-0.03em' }}
            >
              Writing
            </h1>
            <p className="max-w-[340px] text-right text-[13.5px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
              Technology, research, academia, and building software for African institutions.
            </p>
          </div>

          {/* Category filter */}
          <div className="flex gap-0">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                onClick={() => handleCat(cat)}
                className="border-b-2 px-3.5 py-1.5 text-[12.5px] transition-all"
                style={{
                  background: 'transparent',
                  border: 'none',
                  borderBottom: `2px solid ${category === cat ? 'var(--accent)' : 'transparent'}`,
                  color: category === cat ? 'var(--accent)' : 'var(--text2)',
                  cursor: 'pointer',
                  fontFamily: 'inherit',
                }}
              >
                {cat}
              </button>
            ))}
            <div className="ml-auto flex">
              <input
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                placeholder="Search posts…"
                className="input-field max-w-[220px] text-[13px]"
                style={{ padding: '5px 12px' }}
              />
            </div>
          </div>
        </div>

        {/* ── FEATURED ── */}
        {!loading && featured && (
          <div
            className="rv grid gap-10 border-b py-9"
            style={{ borderColor: 'var(--border)', gridTemplateColumns: '1fr 340px' }}
          >
            <div>
              <div className="mb-3.5 flex flex-wrap items-center gap-2">
                <span
                  className="rounded-full border px-2.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.18em]"
                  style={{ color: 'var(--accent)', background: 'var(--glow)', borderColor: 'var(--border-a)' }}
                >
                  {featured.category}
                </span>
                <span className="font-mono text-[10px]" style={{ color: 'var(--text2)' }}>
                  {formatDate(featured.publishedAt)} · {featured.readTime} min
                </span>
                <span
                  className="rounded-full border px-2.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.1em]"
                  style={{ color: 'var(--text3)', borderColor: 'var(--border)' }}
                >
                  Featured
                </span>
              </div>
              <Link
                to={`/blog/${featured.slug}`}
                className="heading-display mb-3 block no-underline transition-colors hover:opacity-80"
                style={{
                  fontSize: 'clamp(1.9rem,2.8vw,2.7rem)',
                  lineHeight: 1.07,
                  letterSpacing: '-0.025em',
                  color: 'var(--text)',
                }}
              >
                {featured.title}
              </Link>
              <p className="mb-4 max-w-[540px] text-[14.5px] leading-[1.82]" style={{ color: 'var(--text2)' }}>
                {featured.summary}
              </p>
              <div className="flex items-center gap-2.5">
                <div
                  className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full font-serif text-[0.7rem] italic text-black"
                  style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}
                >
                  BL
                </div>
                <span className="text-[12px]" style={{ color: 'var(--text2)' }}>
                  <strong style={{ color: 'var(--text)', fontWeight: 500 }}>Brian Lupao</strong> · Africa University
                </span>
                <span className="h-1 w-1 rounded-full" style={{ background: 'var(--border2)' }} />
                <span className="font-mono text-[11px]" style={{ color: 'var(--text2)' }}>
                  {featured.readTime * 200} words
                </span>
              </div>
            </div>
            <Link
              to={`/blog/${featured.slug}`}
              className="block overflow-hidden rounded-2xl no-underline transition-transform hover:scale-[1.02]"
              style={{ background: 'var(--bg1)', border: '1px solid var(--border)', aspectRatio: '16/10' }}
            >
              {featured.coverImage ? (
                <img src={featured.coverImage} alt={featured.title} className="h-full w-full object-cover" />
              ) : (
                <div className="flex h-full flex-col items-center justify-center gap-2">
                  <span className="text-5xl">{CATEGORY_EMOJI[featured.category] || '📝'}</span>
                  <span className="font-mono text-[9px] uppercase tracking-[0.14em]" style={{ color: 'var(--text3)' }}>
                    Cover image
                  </span>
                </div>
              )}
            </Link>
          </div>
        )}

        {/* ── GRID ── */}
        {!loading && gridPosts.length > 0 && (
          <div className="rv">
            <div className="mb-4 mt-7 flex items-center justify-between">
              <span className="font-mono text-[9.5px] uppercase tracking-[0.18em]" style={{ color: 'var(--text3)' }}>
                Recent posts
              </span>
              <span className="font-mono text-[10px]" style={{ color: 'var(--text3)' }}>
                Showing {posts.length} of {total}
              </span>
            </div>
            <div
              className="mb-6 overflow-hidden rounded-2xl"
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(3, 1fr)',
                gap: 1,
                background: 'var(--border)',
                border: '1px solid var(--border)',
              }}
            >
              {gridPosts.map((p) => (
                <Link
                  key={p._id}
                  to={`/blog/${p.slug}`}
                  className="block no-underline transition-colors"
                  style={{ background: 'var(--bg)', padding: '1.5rem' }}
                  onMouseEnter={(e) => (e.currentTarget.style.background = 'var(--bg1)')}
                  onMouseLeave={(e) => (e.currentTarget.style.background = 'var(--bg)')}
                >
                  <span
                    className="mb-2 block font-mono text-[9px] uppercase tracking-[0.14em]"
                    style={{ color: 'var(--accent)' }}
                  >
                    {p.category}
                  </span>
                  <h3
                    className="heading-display mb-2 text-[1rem]"
                    style={{ lineHeight: 1.2 }}
                  >
                    {p.title}
                  </h3>
                  <p className="mb-3 text-[12px] leading-[1.65]" style={{ color: 'var(--text2)' }}>
                    {p.summary}
                  </p>
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px]" style={{ color: 'var(--text3)' }}>
                      {formatDate(p.publishedAt)} · {p.readTime} min
                    </span>
                    <span
                      className="text-[13px] transition-transform group-hover:translate-x-1"
                      style={{ color: 'var(--text3)' }}
                    >
                      →
                    </span>
                  </div>
                </Link>
              ))}
            </div>
          </div>
        )}

        {/* ── NUMBERED LIST ── */}
        {!loading && listPosts.length > 0 && (
          <div className="rv">
            <div className="mb-4 font-mono text-[9.5px] uppercase tracking-[0.18em]" style={{ color: 'var(--text3)' }}>
              Earlier posts
            </div>
            {listPosts.map((p, i) => (
              <Link
                key={p._id}
                to={`/blog/${p.slug}`}
                className="grid items-start gap-5 border-b py-4 no-underline transition-all"
                style={{
                  gridTemplateColumns: 'auto 1fr auto',
                  borderColor: 'var(--border)',
                  borderRadius: 8,
                }}
                onMouseEnter={(e) => { e.currentTarget.style.background = 'var(--bg1)'; e.currentTarget.style.padding = '1rem 0.85rem'; e.currentTarget.style.margin = '0 -0.85rem'; }}
                onMouseLeave={(e) => { e.currentTarget.style.background = ''; e.currentTarget.style.padding = ''; e.currentTarget.style.margin = ''; }}
              >
                <span
                  className="w-[22px] pt-0.5 font-serif text-[1rem] italic"
                  style={{ color: 'var(--text3)' }}
                >
                  {String(gridPosts.length + i + 2).padStart(2, '0')}
                </span>
                <div>
                  <span
                    className="mb-1 block font-mono text-[9px] uppercase tracking-[0.12em]"
                    style={{ color: 'var(--accent)' }}
                  >
                    {p.category}
                  </span>
                  <div className="heading-display text-[0.95rem]" style={{ lineHeight: 1.25 }}>{p.title}</div>
                  <div className="mt-1 font-mono text-[10px]" style={{ color: 'var(--text3)' }}>
                    {formatDate(p.publishedAt)} · {p.readTime} min
                  </div>
                </div>
                <span className="text-[1.4rem] leading-none flex-shrink-0">
                  {CATEGORY_EMOJI[p.category] || '📝'}
                </span>
              </Link>
            ))}
          </div>
        )}

        {/* ── LOADING SKELETONS ── */}
        {loading && (
          <div className="py-8">
            {Array.from({ length: 5 }).map((_, i) => (
              <div
                key={i}
                className="mb-3 animate-pulse rounded-xl p-4"
                style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}
              >
                <div className="mb-2 h-2 w-16 rounded" style={{ background: 'var(--bg2)' }} />
                <div className="mb-1.5 h-5 w-3/4 rounded" style={{ background: 'var(--bg2)' }} />
                <div className="h-2 w-full rounded" style={{ background: 'var(--bg2)' }} />
              </div>
            ))}
          </div>
        )}

        {/* ── EMPTY ── */}
        {!loading && posts.length === 0 && (
          <div className="py-24 text-center">
            <div className="mb-2 font-serif text-[1.8rem] italic" style={{ color: 'var(--text)' }}>No posts found</div>
            <p className="text-[13.5px]" style={{ color: 'var(--text2)' }}>
              {category !== 'All' || search
                ? 'Try a different category or search term.'
                : 'No posts published yet.'}
            </p>
          </div>
        )}

        {/* ── SUBSCRIBE ── */}
        {!loading && posts.length > 0 && (
          <div
            className="rv my-6 grid items-center gap-8 rounded-2xl p-7"
            style={{
              gridTemplateColumns: '1fr auto',
              background: 'var(--bg1)',
              border: '1px solid var(--border)',
            }}
          >
            <div>
              <div className="heading-display mb-1 text-[1.2rem]">Get new writing in your inbox</div>
              <div className="text-[12.5px]" style={{ color: 'var(--text2)' }}>
                No newsletters. Just an email when I publish something worth reading.
              </div>
            </div>
            <div className="flex gap-2">
              <input
                type="email"
                placeholder="you@example.com"
                className="input-field min-w-[200px] text-[13px]"
              />
              <button
                className="rounded-md px-5 py-2 text-[12.5px] font-bold text-black"
                style={{ background: 'var(--accent)' }}
              >
                Subscribe
              </button>
            </div>
          </div>
        )}

        {/* ── PAGINATION ── */}
        {!loading && pages > 1 && (
          <div className="rv mb-16 flex items-center justify-between">
            <span className="font-mono text-[11px]" style={{ color: 'var(--text3)' }}>
              Page {page} of {pages}
            </span>
            <div className="flex gap-1.5">
              {page > 1 && (
                <button
                  onClick={() => setPage((p) => p - 1)}
                  className="rounded-md border px-3 py-1.5 text-[12px] transition-all"
                  style={{ borderColor: 'var(--border)', color: 'var(--text2)', cursor: 'pointer' }}
                >
                  ‹ Prev
                </button>
              )}
              {Array.from({ length: pages }, (_, i) => i + 1)
                .filter((n) => Math.abs(n - page) <= 2)
                .map((n) => (
                  <button
                    key={n}
                    onClick={() => setPage(n)}
                    className="h-8 w-8 rounded-md border text-[12.5px] transition-all"
                    style={{
                      borderColor: n === page ? 'var(--accent)' : 'var(--border)',
                      background: n === page ? 'var(--glow)' : 'transparent',
                      color: n === page ? 'var(--accent)' : 'var(--text2)',
                      cursor: 'pointer',
                    }}
                  >
                    {n}
                  </button>
                ))}
              {page < pages && (
                <button
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-md border px-3 py-1.5 text-[12px] transition-all"
                  style={{ borderColor: 'var(--border)', color: 'var(--text2)', cursor: 'pointer' }}
                >
                  Next ›
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}


// ════════════════════════════════════════════════════════════════════
// 03  FILE: client/src/pages/Article.jsx
// ════════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef, useMemo } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

const CATEGORY_EMOJI = {
  Research: '📊',
  Technology: '⚙️',
  Development: '🛠️',
  Academia: '📚',
  Opinion: '🌍',
};

const slugify = (str) =>
  str
    .toLowerCase()
    .trim()
    .replace(/[^\w\s-]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-');

export default function Article() {
  usePageTheme('article');
  const { slug } = useParams();
  const navigate = useNavigate();
  const containerRef = useRef(null);

  const [post, setPost] = useState(null);
  const [related, setRelated] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [activeHeading, setActiveHeading] = useState('');
  const [readProgress, setReadProgress] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setNotFound(false);
    api
      .get(`/posts/${slug}`)
      .then(({ data }) => {
        if (cancelled) return;
        setPost(data.post);
        // fetch related posts in the same category
        return api.get('/posts', { params: { status: 'published', category: data.post.category, limit: 3 } });
      })
      .then((res) => {
        if (cancelled || !res) return;
        setRelated((res.data.posts || []).filter((p) => p.slug !== slug).slice(0, 2));
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.response?.status === 404) setNotFound(true);
      })
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [slug]);

  useReveal(containerRef, [loading]);

  // Build TOC from markdown headings (## / ###)
  const toc = useMemo(() => {
    if (!post?.content) return [];
    const lines = post.content.split('\n');
    const items = [];
    let sectionNum = 0;
    lines.forEach((line) => {
      const h2 = line.match(/^##\s+(.+)/);
      const h3 = line.match(/^###\s+(.+)/);
      if (h2) {
        sectionNum += 1;
        items.push({ level: 2, text: h2[1].trim(), id: slugify(h2[1]), num: sectionNum });
      } else if (h3) {
        items.push({ level: 3, text: h3[1].trim(), id: slugify(h3[1]) });
      }
    });
    return items;
  }, [post]);

  // Reading progress + TOC scroll-spy
  useEffect(() => {
    const onScroll = () => {
      const total = document.body.scrollHeight - window.innerHeight;
      setReadProgress(total > 0 ? (window.scrollY / total) * 100 : 0);

      const headingEls = toc.map((t) => document.getElementById(t.id)).filter(Boolean);
      let current = '';
      headingEls.forEach((el) => {
        if (el.getBoundingClientRect().top < 140) current = el.id;
      });
      if (current) setActiveHeading(current);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener('scroll', onScroll);
  }, [toc]);

  const headingRenderer = (level) => ({ children, ...props }) => {
    const text = String(children?.[0] ?? '');
    const id = slugify(text);
    const Tag = `h${level}`;
    return (
      <Tag id={id} {...props}>
        {children}
      </Tag>
    );
  };

  const copyLink = () => {
    navigator.clipboard?.writeText(window.location.href);
  };

  if (loading) {
    return (
      <div className="page-enter flex min-h-screen items-center justify-center pt-[58px]">
        <p className="text-sm" style={{ color: 'var(--text2)' }}>Loading article…</p>
      </div>
    );
  }

  if (notFound || !post) {
    return (
      <div className="page-enter flex min-h-screen flex-col items-center justify-center gap-3 pt-[58px]">
        <div className="font-serif text-3xl italic" style={{ color: 'var(--text)' }}>Post not found</div>
        <p className="text-sm" style={{ color: 'var(--text2)' }}>It may have been unpublished or moved.</p>
        <button onClick={() => navigate('/blog')} className="btn-primary mt-2">← Back to blog</button>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh' }}>
      {/* Reading progress bar */}
      <div className="fixed left-0 right-0 top-[58px] z-[499] h-0.5" style={{ background: 'var(--border)' }}>
        <div className="h-full transition-[width] duration-100" style={{ width: `${readProgress}%`, background: 'linear-gradient(90deg, var(--accent), var(--accent3))' }} />
      </div>

      <div className="mx-auto grid max-w-[1100px] grid-cols-[1fr_260px] gap-16 px-6 pt-12">
        <main>
          {/* Header */}
          <div className="rv mb-10 border-b pb-10" style={{ borderColor: 'var(--border)' }}>
            <div className="mb-6 flex items-center gap-2 font-mono text-xs" style={{ color: 'var(--text2)' }}>
              <Link to="/blog" className="no-underline" style={{ color: 'var(--text2)' }}>Blog</Link>
              <span style={{ color: 'var(--text3)' }}>›</span>
              <span>{post.category}</span>
            </div>
            <span className="mb-4 inline-block rounded-full border px-2.5 py-1 font-mono text-[9.5px] uppercase tracking-[0.18em]" style={{ color: 'var(--accent)', background: 'var(--glow)', borderColor: 'var(--border-a)' }}>
              {post.category}
            </span>
            <h1 className="heading-display mb-4" style={{ fontSize: 'clamp(2.2rem,3.5vw,3.4rem)', lineHeight: 1.03, letterSpacing: '-0.035em' }}>
              {post.title}
            </h1>
            <p className="mb-6 border-l-2 pl-4 text-[16px] italic leading-[1.8]" style={{ color: 'var(--text2)', borderColor: 'var(--border-a)' }}>
              {post.summary}
            </p>
            <div className="flex flex-wrap items-center gap-[1.1rem]">
              <div className="flex items-center gap-2.5">
                <div className="flex h-[34px] w-[34px] items-center justify-center rounded-full font-serif text-[0.8rem] italic text-black" style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}>BL</div>
                <div>
                  <div className="text-[13.5px] font-medium" style={{ color: 'var(--text)' }}>Brian Lupao</div>
                  <div className="text-[11px]" style={{ color: 'var(--text2)' }}>Africa University · MSc Researcher</div>
                </div>
              </div>
              <Dot />
              <span className="font-mono text-[11px]" style={{ color: 'var(--text2)' }}>{formatDate(post.publishedAt)}</span>
              <Dot />
              <span className="font-mono text-[11px]" style={{ color: 'var(--text2)' }}>{post.readTime} min read</span>
              <Dot />
              <div className="flex flex-wrap gap-1.5">
                {(post.tags || []).map((t) => (
                  <span key={t} className="rounded-full border px-2.5 py-1 font-mono text-[10.5px]" style={{ borderColor: 'var(--border)', color: 'var(--text2)' }}>{t}</span>
                ))}
              </div>
            </div>
          </div>

          {/* Cover */}
          <div className="rv mb-10 aspect-[16/7] w-full overflow-hidden rounded-[18px]" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
            {post.coverImage ? (
              <img src={post.coverImage} alt="" className="h-full w-full object-cover" />
            ) : (
              <div className="flex h-full flex-col items-center justify-center gap-2">
                <span className="text-5xl">{CATEGORY_EMOJI[post.category] || '📝'}</span>
                <span className="font-mono text-[10px] uppercase tracking-[0.14em]" style={{ color: 'var(--text3)' }}>Cover image</span>
              </div>
            )}
          </div>

          {/* Body */}
          <div className="art-body rv">
            <ReactMarkdown
              components={{
                h2: headingRenderer(2),
                h3: headingRenderer(3),
              }}
            >
              {post.content}
            </ReactMarkdown>
          </div>

          {/* Footer */}
          <div className="rv mt-12 border-t pt-8" style={{ borderColor: 'var(--border)' }}>
            <div className="mb-3 font-mono text-[10px] uppercase tracking-[0.14em]" style={{ color: 'var(--text3)' }}>Share this post</div>
            <div className="mb-8 flex gap-2">
              <ShareButton href={`https://twitter.com/intent/tweet?url=${encodeURIComponent(window.location.href)}&text=${encodeURIComponent(post.title)}`}>𝕏 Twitter</ShareButton>
              <ShareButton href={`https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(window.location.href)}`}>in LinkedIn</ShareButton>
              <button onClick={copyLink} className="rounded-md border px-4 py-1.5 text-[12.5px] transition-all" style={{ borderColor: 'var(--border)', color: 'var(--text2)' }}>🔗 Copy link</button>
            </div>

            {related.length > 0 && (
              <>
                <div className="mb-4 font-mono text-[10px] uppercase tracking-[0.14em]" style={{ color: 'var(--text3)' }}>Continue reading</div>
                <div className="grid grid-cols-2 gap-2.5">
                  {related.map((r) => (
                    <Link key={r._id} to={`/blog/${r.slug}`} className="block rounded-xl p-4 no-underline transition-all hover:-translate-y-0.5" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
                      <span className="mb-1.5 block font-mono text-[9px] uppercase tracking-[0.14em]" style={{ color: 'var(--accent)' }}>{r.category}</span>
                      <div className="font-serif text-[0.9rem] italic leading-[1.2]" style={{ color: 'var(--text)' }}>{r.title}</div>
                      <div className="mt-1 font-mono text-[10px]" style={{ color: 'var(--text3)' }}>{r.readTime} min</div>
                    </Link>
                  ))}
                </div>
              </>
            )}
          </div>
        </main>

        {/* Sidebar */}
        <aside className="rv">
          <div className="sticky top-[78px] flex flex-col gap-3.5">
            {toc.length > 0 && (
              <div className="surface rounded-xl p-4">
                <div className="mb-2.5 border-b pb-2 font-mono text-[9px] uppercase tracking-[0.18em]" style={{ color: 'var(--text3)', borderColor: 'var(--border)' }}>In this article</div>
                {toc.map((item) => (
                  <a
                    key={item.id}
                    href={`#${item.id}`}
                    className={`-ml-2 flex gap-2 rounded border-l-2 px-2 py-1.5 text-[12px] no-underline transition-all ${item.level === 3 ? 'pl-5 text-[11.5px]' : ''}`}
                    style={{
                      borderColor: activeHeading === item.id ? 'var(--accent)' : 'transparent',
                      color: activeHeading === item.id ? 'var(--accent)' : 'var(--text2)',
                      background: activeHeading === item.id ? 'var(--glow2)' : 'transparent',
                    }}
                  >
                    {item.level === 2 && <span className="w-[18px] flex-shrink-0 font-mono text-[10px]" style={{ color: 'var(--text3)' }}>{String(item.num).padStart(2, '0')}</span>}
                    {item.text}
                  </a>
                ))}
              </div>
            )}

            <div className="surface rounded-xl p-4">
              <div className="mb-2.5 border-b pb-2 font-mono text-[9px] uppercase tracking-[0.18em]" style={{ color: 'var(--text3)', borderColor: 'var(--border)' }}>Author</div>
              <div className="mb-2.5 flex h-11 w-11 items-center justify-center rounded-full font-serif text-base italic text-black" style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}>BL</div>
              <div className="text-[13.5px] font-medium" style={{ color: 'var(--text)' }}>Brian Lupao</div>
              <div className="mb-2.5 text-[11px]" style={{ color: 'var(--text2)' }}>Developer · Researcher · Africa University</div>
              <p className="text-[12px] leading-[1.65]" style={{ color: 'var(--text2)' }}>
                Full-stack developer and academic researcher. MSc candidate studying AI governance in Southern African higher education.
              </p>
            </div>

            <div className="rounded-xl border p-4" style={{ background: 'var(--glow)', borderColor: 'var(--border-a)' }}>
              <div className="heading-display mb-1.5 text-[0.95rem]">Book a consultation</div>
              <p className="mb-3 text-[12px] leading-[1.6]" style={{ color: 'var(--text2)' }}>Research collaboration, project discussion, or just a good conversation.</p>
              <Link to="/contact" className="btn-primary block text-center">Get in touch →</Link>
            </div>
          </div>
        </aside>
      </div>

      <div className="pb-16" />
    </div>
  );
}

function Dot() {
  return <div className="h-1 w-1 rounded-full" style={{ background: 'var(--border2)' }} />;
}

function ShareButton({ href, children }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className="rounded-md border px-4 py-1.5 text-[12.5px] no-underline transition-all" style={{ borderColor: 'var(--border)', color: 'var(--text2)' }}>
      {children}
    </a>
  );
}

function formatDate(d) {
  if (!d) return '—';
  return new Date(d).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
}


// ════════════════════════════════════════════════════════════════════
// 04  FILE: client/src/pages/Projects.jsx
// ════════════════════════════════════════════════════════════════════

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


// ════════════════════════════════════════════════════════════════════
// 05  FILE: client/src/pages/About.jsx
// ════════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

export default function About() {
  usePageTheme('about');
  const containerRef = useRef(null);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/site-settings')
      .then(({ data }) => setSettings(data.settings))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  const about = settings?.about || {};
  const social = settings?.social || {};
  const publications = settings?.publications || [];
  const awards = settings?.awards || [];

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[800px] px-6 pt-14">
        <div className="rv eyebrow">Background</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4vw,3.8rem)', lineHeight: 0.95 }}>About</h1>
        <p className="rv text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          Developer, researcher, builder.{about.location ? ` Based in ${about.location}.` : ''}
        </p>
      </div>

      <div className="mx-auto grid max-w-[800px] grid-cols-[180px_1fr] gap-12 px-6 py-10">
        {/* Sidebar */}
        <div className="rv">
          <div className="mb-4 flex h-[140px] w-[140px] items-center justify-center rounded-2xl font-serif text-5xl italic text-white" style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}>
            BL
          </div>
          <div className="mb-3.5 space-y-1 text-[12px] leading-[2]" style={{ color: 'var(--text2)' }}>
            {about.location && <div>📍 {about.location}</div>}
            {about.institution && <div>🎓 {about.institution}</div>}
            {about.email && <div>✉️ {about.email}</div>}
          </div>
          <div className="flex flex-col gap-1.5">
            {social.linkedin && <SocialLink href={social.linkedin}>↗ LinkedIn</SocialLink>}
            {social.github && <SocialLink href={social.github}>↗ GitHub</SocialLink>}
            {social.scholar && <SocialLink href={social.scholar}>↗ Google Scholar</SocialLink>}
            {social.cvUrl && <SocialLink href={social.cvUrl}>↗ Download CV</SocialLink>}
          </div>
        </div>

        {/* Bio */}
        <div className="rv">
          <h3 className="heading-display mb-2 text-[1.1rem]">Hello, I'm Brian.</h3>
          {(about.bio || []).map((p, i) => (
            <p key={i} className="mb-2 text-[13.5px] leading-[1.8]" style={{ color: 'var(--text2)' }}>{p}</p>
          ))}

          {about.researchInterests && (
            <>
              <h3 className="heading-display mb-2 mt-6 text-[1.1rem]">Research interests</h3>
              <p className="mb-2 text-[13.5px] leading-[1.8]" style={{ color: 'var(--text2)' }}>{about.researchInterests}</p>
            </>
          )}

          {(about.education || []).length > 0 && (
            <>
              <h3 className="heading-display mb-2 mt-6 text-[1.1rem]">Education</h3>
              {about.education.map((e, i) => (
                <div key={i} className="py-3" style={{ borderBottom: i < about.education.length - 1 ? '1px solid var(--border)' : 'none' }}>
                  <div className="text-[13.5px] font-medium" style={{ color: 'var(--text)' }}>{e.degree}</div>
                  <div className="my-0.5 text-[12.5px]" style={{ color: 'var(--accent)' }}>{e.school}</div>
                  <div className="font-mono text-[10.5px]" style={{ color: 'var(--text3)' }}>{e.years}</div>
                </div>
              ))}
            </>
          )}
        </div>
      </div>

      {/* Publications */}
      {publications.length > 0 && (
        <div className="mx-auto max-w-[800px] px-6 pb-10">
          <div className="rv heading-display mb-4 text-[1.3rem]">Publications</div>
          <div className="rv space-y-2.5">
            {publications
              .slice()
              .sort((a, b) => (a.order || 0) - (b.order || 0))
              .map((p) => (
                <div key={p._id} className="surface rounded-xl p-4">
                  <div className="mb-1 flex flex-wrap items-center gap-2">
                    <span className="rounded-full border px-2 py-0.5 font-mono text-[9px] uppercase tracking-wide" style={{ borderColor: 'var(--border)', color: 'var(--text3)' }}>{p.type}</span>
                    <span className="font-mono text-[10px]" style={{ color: 'var(--text3)' }}>{p.year}</span>
                    {p.status && p.status !== 'Published' && (
                      <span className="rounded-full border px-2 py-0.5 font-mono text-[9px]" style={{ borderColor: 'var(--border-a)', color: 'var(--accent)' }}>{p.status}</span>
                    )}
                  </div>
                  <div className="mb-1 font-serif text-[1rem] italic" style={{ color: 'var(--text)' }}>{p.title}</div>
                  <div className="text-[12.5px]" style={{ color: 'var(--text2)' }}>
                    {p.venue}
                    {p.coAuthors?.length > 0 && <> · {p.coAuthors.join(', ')}</>}
                  </div>
                  {(p.doi || p.link) && (
                    <a href={p.doi ? `https://doi.org/${p.doi}` : p.link} target="_blank" rel="noreferrer" className="mt-1.5 inline-block font-mono text-[11px] no-underline" style={{ color: 'var(--accent)' }}>
                      {p.doi ? `doi.org/${p.doi}` : 'View →'}
                    </a>
                  )}
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Awards */}
      {awards.length > 0 && (
        <div className="mx-auto max-w-[800px] px-6 pb-16">
          <div className="rv heading-display mb-4 text-[1.3rem]">Awards &amp; Recognition</div>
          <div className="rv grid grid-cols-2 gap-2.5">
            {awards
              .slice()
              .sort((a, b) => b.year - a.year)
              .map((a) => (
                <div key={a._id} className="surface rounded-xl p-4">
                  <div className="mb-2 text-2xl">{a.icon}</div>
                  <div className="mb-0.5 font-serif text-[0.95rem] italic" style={{ color: 'var(--text)' }}>{a.title}</div>
                  <div className="text-[12px]" style={{ color: 'var(--accent)' }}>{a.org}</div>
                  <div className="mt-1 font-mono text-[10px]" style={{ color: 'var(--text3)' }}>{a.year}</div>
                </div>
              ))}
          </div>
        </div>
      )}

      {!publications.length && !awards.length && <div className="pb-10" />}
    </div>
  );
}

function SocialLink({ href, children }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[12px] no-underline transition-all"
      style={{ borderColor: 'var(--border)', color: 'var(--text2)' }}
    >
      {children}
    </a>
  );
}


// ════════════════════════════════════════════════════════════════════
// 06  FILE: client/src/pages/Experience.jsx
// ════════════════════════════════════════════════════════════════════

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


// ════════════════════════════════════════════════════════════════════
// 07  FILE: client/src/pages/Now.jsx
// ════════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

const BADGE_COLOR = {
  green: { color: 'var(--green)', bg: 'rgba(52,211,153,.08)', border: 'rgba(52,211,153,.2)' },
  amber: { color: 'var(--amber)', bg: 'rgba(232,168,56,.08)', border: 'rgba(232,168,56,.2)' },
  blue: { color: 'var(--blue)', bg: 'rgba(96,165,250,.08)', border: 'rgba(96,165,250,.2)' },
  rose: { color: '#fb7185', bg: 'rgba(251,113,133,.08)', border: 'rgba(251,113,133,.2)' },
};

export default function Now() {
  usePageTheme('now');
  const containerRef = useRef(null);
  const [now, setNow] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/site-settings')
      .then(({ data }) => setNow(data.settings.now || {}))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  const sections = [
    { key: 'building', label: 'Building', items: now?.building || [] },
    { key: 'reading', label: 'Reading', items: now?.reading || [] },
    { key: 'learning', label: 'Learning', items: now?.learning || [] },
  ];

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[800px] px-6 pt-14">
        <div className="rv eyebrow">Status</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4vw,3.8rem)', lineHeight: 0.95 }}>Now</h1>
        <p className="rv text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          A living snapshot. Last updated: <strong style={{ color: 'var(--text)' }}>{now?.updatedLabel || '—'}</strong>
        </p>
      </div>

      <div className="mx-auto max-w-[640px] px-6 py-10">
        {sections.map((section) => (
          <div key={section.key} className="mb-9">
            <div className="mb-3.5 border-b pb-2 font-mono text-[9.5px] uppercase tracking-[0.16em]" style={{ color: 'var(--text3)', borderColor: 'var(--border)' }}>
              {section.label}
            </div>
            {section.items.length === 0 && (
              <p className="rv text-[12.5px]" style={{ color: 'var(--text2)' }}>Nothing here yet.</p>
            )}
            {section.items.map((item, i) => {
              const badge = BADGE_COLOR[item.badgeType] || BADGE_COLOR.green;
              return (
                <div
                  key={i}
                  className="rv flex gap-2.5 py-3"
                  style={{ borderBottom: i < section.items.length - 1 ? '1px solid var(--border)' : 'none' }}
                >
                  <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg text-[14px]" style={{ background: 'var(--bg2)', border: '1px solid var(--border)' }}>
                    {item.icon}
                  </div>
                  <div>
                    <div className="mb-0.5 flex flex-wrap items-center gap-1.5 text-[13.5px] font-medium" style={{ color: 'var(--text)' }}>
                      {item.title}
                      {item.badge && (
                        <span className="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[9.5px]" style={{ color: badge.color, background: badge.bg, borderColor: badge.border }}>
                          {item.badge}
                        </span>
                      )}
                    </div>
                    <div className="text-[12px]" style={{ color: 'var(--text2)' }}>{item.description}</div>
                  </div>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}


// ════════════════════════════════════════════════════════════════════
// 08  FILE: client/src/pages/Contact.jsx
// ════════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import emailjs from '@emailjs/browser';
import toast from 'react-hot-toast';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

/*
 * EmailJS sends the message directly to your inbox (set VITE_EMAILJS_*
 * in .env — see README). The same submit ALSO creates a Booking record
 * via /api/bookings so it shows up in the dashboard's Bookings tab,
 * with the requested date defaulting to "now" if the form doesn't ask
 * for a specific date.
 */

const EMAILJS_SERVICE_ID = import.meta.env.VITE_EMAILJS_SERVICE_ID;
const EMAILJS_TEMPLATE_ID = import.meta.env.VITE_EMAILJS_TEMPLATE_ID;
const EMAILJS_PUBLIC_KEY = import.meta.env.VITE_EMAILJS_PUBLIC_KEY;

export default function Contact() {
  usePageTheme('contact');
  const containerRef = useRef(null);
  const formRef = useRef(null);

  const [settings, setSettings] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState({ name: '', email: '', subject: '', message: '' });

  useEffect(() => {
    api.get('/site-settings').then(({ data }) => setSettings(data.settings));
  }, []);

  useReveal(containerRef, []);

  const contact = settings?.contact || {};

  const handleChange = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name || !form.email || !form.message) {
      toast.error('Please fill in your name, email, and message.');
      return;
    }
    setSubmitting(true);

    try {
      // 1. Create a booking record so it appears in the dashboard
      await api
        .post('/bookings', {
          name: form.name,
          email: form.email,
          description: `${form.subject ? `[${form.subject}] ` : ''}${form.message}`,
          date: new Date().toISOString(),
        })
        .catch(() => null); // don't block the email send if this fails

      // 2. Send the actual email via EmailJS, if configured
      if (EMAILJS_SERVICE_ID && EMAILJS_TEMPLATE_ID && EMAILJS_PUBLIC_KEY && formRef.current) {
        await emailjs.sendForm(EMAILJS_SERVICE_ID, EMAILJS_TEMPLATE_ID, formRef.current, EMAILJS_PUBLIC_KEY);
      }

      toast.success('Message sent — thanks!');
      setForm({ name: '', email: '', subject: '', message: '' });
    } catch (err) {
      toast.error('Could not send message. Please try emailing directly.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[820px] px-6 pb-16 pt-14">
        <div className="rv eyebrow">Get in touch</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4vw,3.8rem)', lineHeight: 0.95 }}>Contact</h1>
        <p className="rv mb-10 text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          Open to research collaborations, project discussions, or a good conversation about technology and Africa.
        </p>

        <div className="grid grid-cols-1 gap-12 md:grid-cols-2">
          {/* Form */}
          <form ref={formRef} onSubmit={handleSubmit} className="rv">
            <div className="mb-4">
              <label className="field-label">Your name</label>
              <input name="name" value={form.name} onChange={handleChange} placeholder="Jane Smith" className="input-field" />
            </div>
            <div className="mb-4">
              <label className="field-label">Email</label>
              <input name="email" type="email" value={form.email} onChange={handleChange} placeholder="jane@example.com" className="input-field" />
            </div>
            <div className="mb-4">
              <label className="field-label">Subject</label>
              <input name="subject" value={form.subject} onChange={handleChange} placeholder="Research collaboration, project, etc." className="input-field" />
            </div>
            <div className="mb-4">
              <label className="field-label">Message</label>
              <textarea name="message" value={form.message} onChange={handleChange} placeholder="What's on your mind?" className="input-field min-h-[105px] resize-y" />
            </div>
            <button type="submit" disabled={submitting} className="w-full rounded-md py-2.5 text-[13.5px] font-bold text-black transition-all disabled:opacity-60" style={{ background: 'var(--accent)' }}>
              {submitting ? 'Sending…' : 'Send message →'}
            </button>
          </form>

          {/* Direct details */}
          <div className="rv">
            <div className="mb-4 font-mono text-[9.5px] uppercase tracking-[0.18em]" style={{ color: 'var(--text3)' }}>Direct contact</div>
            {contact.email && <ContactRow icon="✉️" label="Email" value={contact.email} />}
            {contact.institution && <ContactRow icon="🏛" label="Institution" value={contact.institution} />}
            {contact.linkedin && <ContactRow icon="💼" label="LinkedIn" value={contact.linkedin} />}
            {contact.responseTime && <ContactRow icon="⏱" label="Response time" value={contact.responseTime} last />}

            {contact.collaborationNote && (
              <div className="mt-6 rounded-xl border p-4 text-[13px] leading-[1.7]" style={{ background: 'var(--glow)', borderColor: 'var(--border-a)', color: 'var(--text2)' }}>
                <div className="heading-display mb-1 text-[1rem]" style={{ color: 'var(--accent)' }}>Open to collaboration</div>
                {contact.collaborationNote}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function ContactRow({ icon, label, value, last }) {
  return (
    <div className="flex items-center gap-2.5 py-3" style={{ borderBottom: last ? 'none' : '1px solid var(--border)' }}>
      <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg text-[15px]" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
        {icon}
      </div>
      <div>
        <div className="font-mono text-[10.5px]" style={{ color: 'var(--text3)' }}>{label}</div>
        <div className="text-[13px]" style={{ color: 'var(--text)' }}>{value}</div>
      </div>
    </div>
  );
}


// ════════════════════════════════════════════════════════════════════
// 09  FILE: client/src/pages/SignIn.jsx
// ════════════════════════════════════════════════════════════════════

import { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import usePageTheme from '../hooks/usePageTheme';

export default function SignIn() {
  usePageTheme('signin');
  const { signin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await signin(email, password);
      toast.success('Signed in');
      const dest = location.state?.from?.pathname || '/dashboard';
      navigate(dest, { replace: true });
    } catch (err) {
      toast.error(err.message || 'Sign in failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="flex min-h-screen items-center justify-center px-8 pt-[58px]"
      style={{ background: 'radial-gradient(ellipse at 50% 0%, var(--glow) 0%, transparent 55%)' }}
    >
      <div className="relative w-full max-w-[400px] overflow-hidden rounded-3xl p-10" style={{ background: 'var(--bg1)', border: '1px solid var(--border2)' }}>
        <div
          className="pointer-events-none absolute -right-16 -top-16 h-52 w-52 rounded-full"
          style={{ background: `radial-gradient(circle, var(--glow), transparent 70%)` }}
        />

        <div className="mb-7 text-center">
          <div
            className="mb-2.5 inline-flex h-12 w-12 items-center justify-center rounded-xl font-serif text-[1.15rem] italic text-black"
            style={{ background: 'var(--accent)' }}
          >
            BL
          </div>
          <h2 className="heading-display text-[1.4rem]">Welcome back</h2>
          <p className="text-[12.5px]" style={{ color: 'var(--text2)' }}>
            Sign in to your account
          </p>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="mb-4">
            <label className="field-label">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="brian@africau.edu"
              className="input-field"
            />
          </div>
          <div className="mb-3">
            <label className="field-label">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="input-field"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md py-2.5 text-[13.5px] font-bold transition-all disabled:opacity-60"
            style={{ background: 'var(--accent2)', color: '#fff' }}
          >
            {submitting ? 'Signing in…' : 'Sign in →'}
          </button>
        </form>

        <div className="mt-4 text-center text-[12.5px]" style={{ color: 'var(--text2)' }}>
          No account?{' '}
          <Link to="/signup" className="font-medium no-underline" style={{ color: 'var(--accent)' }}>
            Sign up
          </Link>
        </div>
      </div>
    </div>
  );
}


// ════════════════════════════════════════════════════════════════════
// 10  FILE: client/src/pages/SignUp.jsx
// ════════════════════════════════════════════════════════════════════

import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import usePageTheme from '../hooks/usePageTheme';

export default function SignUp() {
  usePageTheme('signup');
  const { signup, signin } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await signup(email, password);
      await signin(email, password);
      toast.success('Account created');
      navigate('/dashboard', { replace: true });
    } catch (err) {
      toast.error(err.message || 'Sign up failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="flex min-h-screen items-center justify-center px-8 pt-[58px]"
      style={{ background: 'radial-gradient(ellipse at 50% 0%, var(--glow) 0%, transparent 55%)' }}
    >
      <div className="relative w-full max-w-[400px] overflow-hidden rounded-3xl p-10" style={{ background: 'var(--bg1)', border: '1px solid var(--border2)' }}>
        <div
          className="pointer-events-none absolute -right-16 -top-16 h-52 w-52 rounded-full"
          style={{ background: `radial-gradient(circle, var(--glow), transparent 70%)` }}
        />

        <div className="mb-7 text-center">
          <div
            className="mb-2.5 inline-flex h-12 w-12 items-center justify-center rounded-xl font-serif text-[1.15rem] italic text-black"
            style={{ background: 'var(--accent)' }}
          >
            BL
          </div>
          <h2 className="heading-display text-[1.4rem]">Create account</h2>
          <p className="text-[12.5px]" style={{ color: 'var(--text2)' }}>
            The first account created becomes the site admin
          </p>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="mb-4">
            <label className="field-label">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="input-field"
            />
          </div>
          <div className="mb-3">
            <label className="field-label">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="input-field"
            />
            <p className="mt-1 text-[11px]" style={{ color: 'var(--text3)' }}>
              8+ characters, with an uppercase letter, lowercase letter, and a number.
            </p>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md py-2.5 text-[13.5px] font-bold transition-all disabled:opacity-60"
            style={{ background: 'var(--accent2)', color: '#fff' }}
          >
            {submitting ? 'Creating…' : 'Create account →'}
          </button>
        </form>

        <div className="mt-4 text-center text-[12.5px]" style={{ color: 'var(--text2)' }}>
          Have an account?{' '}
          <Link to="/signin" className="font-medium no-underline" style={{ color: 'var(--accent)' }}>
            Sign in
          </Link>
        </div>
      </div>
    </div>
  );
}


// ════════════════════════════════════════════════════════════════════
// 11  FILE: client/src/pages/NotFound.jsx
// ════════════════════════════════════════════════════════════════════

import { Link } from 'react-router-dom';
import usePageTheme from '../hooks/usePageTheme';

export default function NotFound() {
  usePageTheme('home');

  return (
    <div className="flex min-h-screen items-center justify-center pt-[58px]">
      <div className="text-center">
        <div className="font-serif text-[5rem] italic" style={{ color: 'var(--accent)' }}>
          404
        </div>
        <p className="mt-2 text-sm" style={{ color: 'var(--text2)' }}>
          That page doesn't exist.
        </p>
        <Link to="/" className="btn-primary mt-6 inline-block">
          Back home →
        </Link>
      </div>
    </div>
  );
}
