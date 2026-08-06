import { FaThumbsUp, FaMessage, FaShare, FaCopy } from 'react-icons/fa6';

/**
 * Reusable engagement action bar — Like, Comments, Share, Copy link.
 * Extracted from Article.jsx for use across all portfolio sections.
 */
export default function EngagementBar({ engagement = {}, liked, onLike, onComments, onShare }) {
  return (
    <div className="article-action-bar">
      <button type="button" onClick={onLike} className={liked ? 'is-active' : ''}>
        <FaThumbsUp /> {liked ? 'Liked' : 'Like'} <span>{engagement.likes || 0}</span>
      </button>
      <button type="button" onClick={onComments}>
        <FaMessage /> Comments <span>{engagement.commentCount || engagement.comments?.length || 0}</span>
      </button>
      <button type="button" onClick={onShare}><FaShare /> Share</button>
      <button type="button" onClick={onShare}><FaCopy /> Copy link</button>
    </div>
  );
}
