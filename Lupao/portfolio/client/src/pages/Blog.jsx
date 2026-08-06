import { useState, useEffect, useMemo, useRef } from 'react';
import { Link } from 'react-router-dom';
import { FaMagnifyingGlass, FaPlay, FaClock, FaMessage, FaThumbsUp, FaUser } from 'react-icons/fa6';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import { fallbackPosts } from '../data/fallbackPortfolioData';

const FILTERS = ['All', 'Research', 'Technology', 'Development', 'Academia'];

function formatDate(value) {
  if (!value) return 'Recently';
  return new Date(value).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function getThumb(post, index) {
  const palette = [
    ['#111827', '#f59e0b'],
    ['#0f172a', '#22d3ee'],
    ['#14532d', '#86efac'],
    ['#3b0764', '#c084fc'],
    ['#431407', '#fb923c'],
  ];
  const [from, to] = palette[index % palette.length];
  return { from, to };
}

export default function Blog() {
  usePageTheme('blog');
  const containerRef = useRef(null);
  const [posts, setPosts] = useState(fallbackPosts);
  const [activeFilter, setActiveFilter] = useState('All');
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/blog', { params: { limit: 24 } })
      .then((res) => setPosts(res.data.posts?.length ? res.data.posts : fallbackPosts))
      .catch(() => setPosts(fallbackPosts))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading, activeFilter, query]);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    return posts.filter((post) => {
      const categoryMatch = activeFilter === 'All' || post.category === activeFilter;
      const text = [post.title, post.summary, post.excerpt, post.category, ...(post.tags || [])].join(' ').toLowerCase();
      return categoryMatch && (!term || text.includes(term));
    });
  }, [posts, activeFilter, query]);

  const featured = filtered[0];
  const rest = filtered.slice(1);

  if (loading) {
    return <div className="page-enter flex min-h-screen items-center justify-center"><p className="text-[13px]" style={{ color: 'var(--text2)' }}>Loading writing channel...</p></div>;
  }

  return (
    <div id="pg-blog" ref={containerRef} className="page-enter blog-channel-page">
      <div className="blog-channel-shell">
        <section className="blog-channel-hero rv">
          <div>
            <div className="blog-channel-kicker">Brian Lupao Writing Channel</div>
            <h1>Research, builds, and field notes.</h1>
            <p>
              A reading feed for AI governance, student systems, institutional technology, and the practical lessons behind the portfolio.
            </p>
          </div>
          <div className="blog-channel-search" role="search">
            <FaMagnifyingGlass />
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search posts, systems, research..." />
          </div>
        </section>

        <div className="blog-channel-tabs rv" aria-label="Blog filters">
          {FILTERS.map((filter) => (
            <button key={filter} type="button" className={activeFilter === filter ? 'is-active' : ''} onClick={() => setActiveFilter(filter)}>
              {filter}
            </button>
          ))}
        </div>

        {featured && (
          <Link to={`/blog/${featured.slug}`} className="blog-watch-card rv">
            <div className="blog-watch-thumb" style={{ '--thumb-from': getThumb(featured, 0).from, '--thumb-to': getThumb(featured, 0).to }}>
              <div className="blog-play"><FaPlay /></div>
              <span>{featured.readTime || 6} min read</span>
            </div>
            <div className="blog-watch-copy">
              <div className="blog-meta-line"><span>{featured.category}</span><span>{formatDate(featured.publishedAt)}</span></div>
              <h2>{featured.title}</h2>
              <p>{featured.summary || featured.excerpt || 'A practical essay from the portfolio archive.'}</p>
              <div className="blog-channel-author"><span>BL</span><strong>Brian Lupao</strong><small>Africa University</small></div>
            </div>
          </Link>
        )}

        <div className="blog-feed-head rv">
          <div>
            <strong>{filtered.length} posts</strong>
            <span>{activeFilter === 'All' ? 'All writing' : activeFilter}</span>
          </div>
          <Link to="/contact">Suggest a topic</Link>
        </div>

        <section className="blog-video-grid rv">
          {rest.map((post, index) => {
            const thumb = getThumb(post, index + 1);
            return (
              <Link key={post._id || post.slug} to={`/blog/${post.slug}`} className="blog-video-card">
                <div className="blog-video-thumb" style={{ '--thumb-from': thumb.from, '--thumb-to': thumb.to }}>
                  <span className="blog-video-category">{post.category}</span>
                  <span className="blog-video-duration">{post.readTime || 5} min</span>
                </div>
                <div className="blog-video-info">
                  <div className="blog-video-avatar">BL</div>
                  <div>
                    <h3>{post.title}</h3>
                    <p>{post.summary || post.excerpt || 'Open the post to read the full note.'}</p>
                    <div className="blog-video-stats">
                      <span><FaUser /> Brian Lupao</span>
                      <span><FaClock /> {formatDate(post.publishedAt)}</span>
                      <span><FaThumbsUp /> {post.likes || 0}</span>
                      <span><FaMessage /> Discuss</span>
                    </div>
                  </div>
                </div>
              </Link>
            );
          })}
        </section>

        {filtered.length === 0 && (
          <div className="blog-empty-state rv">No writing matched that search yet.</div>
        )}
      </div>
    </div>
  );
}
