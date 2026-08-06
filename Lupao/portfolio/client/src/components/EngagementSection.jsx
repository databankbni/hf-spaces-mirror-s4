import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { FaPaperPlane, FaTrash } from 'react-icons/fa6';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import EngagementBar from './EngagementBar';

function initials(name = 'Reader') {
  return String(name).split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase() || 'BL';
}

function formatDate(value) {
  if (!value) return 'Recently';
  return new Date(value).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function storageKey(slug) { return `portfolio-engagement:${slug}`; }

function readLocal(slug) {
  try {
    const raw = JSON.parse(localStorage.getItem(storageKey(slug)) || '{}');
    const comments = Array.isArray(raw.comments) ? raw.comments : [];
    return { likes: Number.isFinite(raw.likes) ? raw.likes : 0, liked: !!raw.liked, comments, commentCount: comments.length };
  } catch { return { likes: 0, liked: false, comments: [], commentCount: 0 }; }
}

function writeLocal(slug, data) {
  try { localStorage.setItem(storageKey(slug), JSON.stringify(data)); } catch { /* silent */ }
}

/**
 * Self-contained engagement section for any portfolio page/section.
 * Manages its own like/comment/share state with localStorage persistence.
 * Props: pageSlug — unique key like "home", "projects", "blog", etc.
 */
export default function EngagementSection({ pageSlug }) {
  const { user } = useAuth();
  const commentsRef = useRef(null);
  const [engagement, setEngagement] = useState(() => readLocal(pageSlug));
  const [commentText, setCommentText] = useState('');
  const [commenting, setCommenting] = useState(false);
  const userKey = user?._id || user?.id || '';

  useEffect(() => { setEngagement(readLocal(pageSlug)); }, [pageSlug]);

  const handleLike = () => {
    if (!user) { toast.error('Sign in to react'); return; }
    setEngagement((cur) => {
      const next = { ...cur, liked: !cur.liked, likes: cur.liked ? Math.max(0, cur.likes - 1) : cur.likes + 1 };
      writeLocal(pageSlug, next);
      return next;
    });
    toast.success('Reaction saved');
  };

  const handleComment = (e) => {
    e.preventDefault();
    if (!user) { toast.error('Sign in to comment'); return; }
    const text = commentText.trim();
    if (!text) return;
    setCommenting(true);
    const userName = user.name || user.username || user.email || 'Reader';
    const newComment = {
      _id: `local-${Date.now()}`, userId: userKey, userName,
      avatar: initials(userName), text, createdAt: new Date().toISOString(), likes: 0,
    };
    setEngagement((cur) => {
      const next = { ...cur, comments: [newComment, ...cur.comments], commentCount: cur.comments.length + 1 };
      writeLocal(pageSlug, next);
      return next;
    });
    setCommentText('');
    setCommenting(false);
    toast.success('Comment posted');
  };

  const deleteComment = (comment) => {
    setEngagement((cur) => {
      const comments = cur.comments.filter((c) => c._id !== comment._id);
      const next = { ...cur, comments, commentCount: comments.length };
      writeLocal(pageSlug, next);
      return next;
    });
    toast.success('Comment removed');
  };

  const copyLink = async () => {
    await navigator.clipboard?.writeText(window.location.href);
    toast.success('Link copied');
  };

  return (
    <section className="engagement-section">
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

      {/* Comments Panel */}
      <div ref={commentsRef} className="article-comments">
        <div className="article-comments-head">
          <h3>{engagement.comments.length} Comments</h3>
          <span>Public discussion</span>
        </div>

        {!user ? (
          <div className="comment-signin-box">
            <strong>Join the discussion</strong>
            <p>Sign in to comment, react, and keep the conversation attached to your profile.</p>
            <div><Link to="/signin">Sign in</Link><Link to="/signup">Create account</Link></div>
          </div>
        ) : (
          <form onSubmit={handleComment} className="comment-composer">
            <div className="comment-avatar">{initials(user.name || user.username || user.email)}</div>
            <div>
              <textarea value={commentText} maxLength={1000} onChange={(e) => setCommentText(e.target.value)} placeholder="Add a comment..." />
              <div className="comment-composer-actions">
                <span>{1000 - commentText.length} characters left</span>
                <button type="submit" disabled={commenting || !commentText.trim()}><FaPaperPlane /> {commenting ? 'Posting' : 'Comment'}</button>
              </div>
            </div>
          </form>
        )}

        <div className="comment-thread">
          {engagement.comments.length === 0 ? (
            <div className="comment-empty">No comments yet. Be the first to respond.</div>
          ) : engagement.comments.map((comment) => {
            const canDelete = user && (comment.userId === userKey || user.isAdmin);
            return (
              <article key={comment._id} className="comment-item">
                <div className="comment-avatar">{comment.avatar || initials(comment.userName)}</div>
                <div>
                  <div className="comment-meta"><strong>{comment.userName || 'Reader'}</strong><span>{formatDate(comment.createdAt)}</span></div>
                  <p>{comment.text}</p>
                  <div className="comment-actions">
                    <button type="button">Reply</button>
                    <button type="button">Like</button>
                    {canDelete && <button type="button" onClick={() => deleteComment(comment)} className="danger"><FaTrash /> Delete</button>}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
