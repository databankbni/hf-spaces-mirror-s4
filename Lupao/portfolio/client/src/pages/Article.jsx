import { useState, useEffect, useRef, useMemo } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import toast from 'react-hot-toast';
import { FaArrowLeft, FaClock, FaCopy, FaMessage, FaPaperPlane, FaShare, FaThumbsUp, FaTrash } from 'react-icons/fa6';
import EngagementBar from '../components/EngagementBar';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import { fallbackPosts } from '../data/fallbackPortfolioData';

const slugify = (str) => String(str || '')
  .toLowerCase()
  .trim()
  .replace(/[^\w\s-]/g, '')
  .replace(/\s+/g, '-')
  .replace(/-+/g, '-');

function formatDate(value) {
  if (!value) return 'Recently';
  return new Date(value).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
}

function shortDate(value) {
  if (!value) return 'Recently';
  return new Date(value).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function initials(name = 'Reader') {
  return String(name).split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase() || 'BL';
}

function localEngagementKey(slug) {
  return `portfolio-blog-engagement:${slug}`;
}

function readLocalEngagement(slug, fallbackLikes = 0) {
  if (typeof window === 'undefined') return { likes: fallbackLikes, liked: false, comments: [], commentCount: 0 };
  try {
    const stored = JSON.parse(window.localStorage.getItem(localEngagementKey(slug)) || '{}');
    const comments = Array.isArray(stored.comments) ? stored.comments : [];
    return {
      likes: Number.isFinite(stored.likes) ? stored.likes : fallbackLikes,
      liked: Boolean(stored.liked),
      comments,
      commentCount: comments.length,
    };
  } catch {
    return { likes: fallbackLikes, liked: false, comments: [], commentCount: 0 };
  }
}

function writeLocalEngagement(slug, next) {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(localEngagementKey(slug), JSON.stringify(next));
}

export default function Article() {
  usePageTheme('article');
  const { slug } = useParams();
  const navigate = useNavigate();
  const containerRef = useRef(null);
  const commentsRef = useRef(null);
  const { user } = useAuth();

  const [post, setPost] = useState(null);
  const [related, setRelated] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [readProgress, setReadProgress] = useState(0);
  const [engagement, setEngagement] = useState({ likes: 0, liked: false, comments: [], commentCount: 0 });
  const [commentText, setCommentText] = useState('');
  const [commenting, setCommenting] = useState(false);

  const userKey = user?._id || user?.id || user?.email || '';

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setNotFound(false);

    api.get(`/blog/${slug}`)
      .then(({ data }) => {
        if (cancelled) return null;
        const localPost = fallbackPosts.find((item) => item.slug === slug);
        const resolvedPost = data && typeof data === 'object' && data.slug ? data : localPost;
        if (!resolvedPost) {
          setNotFound(true);
          return null;
        }
        setPost(resolvedPost);
        return api.get('/blog', { params: { status: 'published', limit: 8 } })
          .catch(() => ({ data: { posts: fallbackPosts } }));
      })
      .then((res) => {
        if (cancelled || !res) return;
        const list = Array.isArray(res.data.posts) && res.data.posts.length ? res.data.posts : fallbackPosts;
        setRelated(list.filter((item) => item.slug !== slug).slice(0, 5));
      })
      .catch(() => {
        if (cancelled) return;
        const localPost = fallbackPosts.find((item) => item.slug === slug);
        if (localPost) {
          setPost(localPost);
          setRelated(fallbackPosts.filter((item) => item.slug !== slug).slice(0, 5));
        } else {
          setNotFound(true);
        }
      })
      .finally(() => !cancelled && setLoading(false));

    return () => { cancelled = true; };
  }, [slug]);

  useEffect(() => {
    let cancelled = false;
    api.get(`/blog/${slug}/engagement`, { params: userKey ? { userId: userKey } : {} })
      .then(({ data }) => {
        if (cancelled) return;
        if (!data || typeof data !== 'object' || Array.isArray(data)) {
          setEngagement(readLocalEngagement(slug, post?.likes || 0));
          return;
        }
        setEngagement({ likes: data.likes || post?.likes || 0, liked: Boolean(data.liked), comments: data.comments || [], commentCount: data.commentCount || 0 });
      })
      .catch(() => {
        if (!cancelled) setEngagement(readLocalEngagement(slug, post?.likes || 0));
      });
    return () => { cancelled = true; };
  }, [slug, userKey, post?.likes]);

  useEffect(() => {
    const onScroll = () => {
      const total = document.body.scrollHeight - window.innerHeight;
      setReadProgress(total > 0 ? Math.min(100, Math.max(0, (window.scrollY / total) * 100)) : 0);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useReveal(containerRef, [loading, slug]);

  const toc = useMemo(() => {
    if (!post?.content) return [];
    return post.content.split('\n').map((line) => line.match(/^##\s+(.+)/)?.[1]).filter(Boolean).slice(0, 6);
  }, [post?.content]);

  const components = useMemo(() => ({
    h2({ children, ...props }) {
      const text = String(children?.[0] || '');
      return <h2 id={slugify(text)} {...props}>{children}</h2>;
    },
    h3({ children, ...props }) {
      const text = String(children?.[0] || '');
      return <h3 id={slugify(text)} {...props}>{children}</h3>;
    },
  }), []);

  const copyLink = async () => {
    await navigator.clipboard?.writeText(window.location.href);
    toast.success('Link copied');
  };

  const handleLike = async () => {
    if (!user) {
      toast.error('Sign in to react');
      return;
    }
    try {
      const { data } = await api.post(`/blog/${slug}/like`);
      setEngagement((current) => ({ ...current, likes: data.likes, liked: data.liked }));
    } catch (err) {
      setEngagement((current) => {
        const next = { ...current, liked: !current.liked, likes: current.liked ? Math.max(0, current.likes - 1) : current.likes + 1 };
        writeLocalEngagement(slug, next);
        return next;
      });
      toast.success('Reaction saved locally');
    }
  };

  const handleComment = async (event) => {
    event.preventDefault();
    if (!user) {
      toast.error('Sign in to comment');
      return;
    }
    const text = commentText.trim();
    if (!text) return;
    setCommenting(true);
    try {
      const userName = user.name || user.username || user.email || 'Reader';
      const { data } = await api.post(`/blog/${slug}/comments`, { text, userName });
      setEngagement((current) => ({ ...current, comments: [data.comment, ...current.comments], commentCount: data.commentCount }));
      setCommentText('');
      toast.success('Comment posted');
    } catch (err) {
      const userName = user.name || user.username || user.email || 'Reader';
      const localComment = {
        _id: `local-comment-${Date.now()}`,
        userId: userKey || 'local-user',
        userName,
        avatar: initials(userName),
        text,
        createdAt: new Date().toISOString(),
        likes: 0,
      };
      setEngagement((current) => {
        const next = { ...current, comments: [localComment, ...current.comments], commentCount: current.comments.length + 1 };
        writeLocalEngagement(slug, next);
        return next;
      });
      setCommentText('');
      toast.success('Comment saved locally');
    } finally {
      setCommenting(false);
    }
  };

  const deleteComment = async (comment) => {
    try {
      const { data } = await api.delete(`/blog/${slug}/comments/${comment._id}`);
      setEngagement((current) => ({ ...current, comments: current.comments.filter((item) => item._id !== comment._id), commentCount: data.commentCount }));
      toast.success('Comment deleted');
    } catch (err) {
      setEngagement((current) => {
        const comments = current.comments.filter((item) => item._id !== comment._id);
        const next = { ...current, comments, commentCount: comments.length };
        writeLocalEngagement(slug, next);
        return next;
      });
      toast.success('Comment removed locally');
    }
  };

  if (loading) {
    return <div className="page-enter article-watch-page flex min-h-screen items-center justify-center"><p style={{ color: 'var(--text2)' }}>Loading article...</p></div>;
  }

  if (notFound || !post) {
    return (
      <div className="page-enter article-watch-page flex min-h-screen flex-col items-center justify-center gap-3">
        <h1 className="text-3xl font-black" style={{ color: 'var(--text)' }}>Post not found</h1>
        <p style={{ color: 'var(--text2)' }}>It may have been unpublished or moved.</p>
        <button type="button" onClick={() => navigate('/blog')} className="article-pill-button">Back to blog</button>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="page-enter article-watch-page">
      <div className="article-progress"><span style={{ width: `${readProgress}%` }} /></div>

      <div className="article-watch-shell">
        <main className="article-main-column">
          <button type="button" onClick={() => navigate('/blog')} className="article-back"><FaArrowLeft /> Back to writing</button>

          <article className="article-watch-card rv">
            <header className="article-watch-header">
              <div className="article-meta-row">
                <span>{post.category}</span>
                <span>{formatDate(post.publishedAt)}</span>
                <span><FaClock /> {post.readTime || 6} min read</span>
              </div>
              <h1>{post.title}</h1>
              <p>{post.summary || post.excerpt}</p>
            </header>

            <div className="article-author-strip">
              <div className="article-author-mark">BL</div>
              <div>
                <strong>Brian Lupao</strong>
                <span>Africa University | developer, researcher, systems builder</span>
              </div>
              <Link to="/contact" className="article-subscribe">Collaborate</Link>
            </div>

            <EngagementBar
              engagement={engagement}
              liked={engagement.liked}
              onLike={handleLike}
              onComments={() => commentsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
              onShare={copyLink}
            />

            <section className="article-description-box">
              <strong>{engagement.likes} reactions</strong>
              <span>{engagement.commentCount || engagement.comments.length} comments</span>
              <p>{post.summary || 'A portfolio essay by Brian Lupao.'}</p>
              {!!toc.length && (
                <div className="article-toc-inline">
                  {toc.map((item) => <a key={item} href={`#${slugify(item)}`}>{item}</a>)}
                </div>
              )}
            </section>

            <div className="art-body article-reader-body">
              <ReactMarkdown components={components}>{post.content}</ReactMarkdown>
            </div>
          </article>

          <CommentsPanel
            refEl={commentsRef}
            user={user}
            userKey={userKey}
            comments={engagement.comments}
            commentText={commentText}
            setCommentText={setCommentText}
            commenting={commenting}
            onSubmit={handleComment}
            onDelete={deleteComment}
          />
        </main>

        <aside className="article-side-rail rv">
          <div className="article-rail-card">
            <div className="article-rail-title">Up next</div>
            {related.map((item, index) => (
              <Link key={item._id || item.slug} to={`/blog/${item.slug}`} className="article-up-next">
                <div className="article-up-thumb"><span>{String(index + 1).padStart(2, '0')}</span></div>
                <div>
                  <strong>{item.title}</strong>
                  <span>{item.category} | {shortDate(item.publishedAt)} | {item.readTime || 5} min</span>
                </div>
              </Link>
            ))}
          </div>
        </aside>
      </div>
    </div>
  );
}

// ActionBar is now imported from ../components/EngagementBar

function CommentsPanel({ refEl, user, userKey, comments, commentText, setCommentText, commenting, onSubmit, onDelete }) {
  return (
    <section ref={refEl} className="article-comments rv">
      <div className="article-comments-head">
        <h2>{comments.length} Comments</h2>
        <span>Public discussion</span>
      </div>

      {!user ? (
        <div className="comment-signin-box">
          <strong>Join the discussion</strong>
          <p>Sign in to comment, react, and keep the conversation attached to your profile.</p>
          <div>
            <Link to="/signin">Sign in</Link>
            <Link to="/signup">Create account</Link>
          </div>
        </div>
      ) : (
        <form onSubmit={onSubmit} className="comment-composer">
          <div className="comment-avatar">{initials(user.name || user.username || user.email || 'Reader')}</div>
          <div>
            <textarea value={commentText} maxLength={1000} onChange={(event) => setCommentText(event.target.value)} placeholder="Add a comment..." />
            <div className="comment-composer-actions">
              <span>{1000 - commentText.length} characters left</span>
              <button type="submit" disabled={commenting || !commentText.trim()}><FaPaperPlane /> {commenting ? 'Posting' : 'Comment'}</button>
            </div>
          </div>
        </form>
      )}

      <div className="comment-thread">
        {comments.length === 0 ? (
          <div className="comment-empty">No comments yet. Be the first to respond.</div>
        ) : comments.map((comment) => {
          const canDelete = user && (comment.userId === userKey || user.isAdmin);
          return (
            <article key={comment._id} className="comment-item">
              <div className="comment-avatar">{comment.avatar || initials(comment.userName)}</div>
              <div>
                <div className="comment-meta"><strong>{comment.userName || 'Reader'}</strong><span>{formatDate(comment.createdAt)}</span></div>
                <p>{comment.text}</p>
                <div className="comment-actions"><button type="button">Reply</button><button type="button">Like</button>{canDelete && <button type="button" onClick={() => onDelete(comment)} className="danger"><FaTrash /> Delete</button>}</div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

