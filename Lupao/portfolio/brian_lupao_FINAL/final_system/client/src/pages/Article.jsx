// ═════════════════════════════════════════════════════════════════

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
