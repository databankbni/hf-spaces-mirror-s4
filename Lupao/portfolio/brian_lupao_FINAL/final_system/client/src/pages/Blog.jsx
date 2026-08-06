// ═════════════════════════════════════════════════════════════════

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
