import { Router } from 'express';
import mongoose from 'mongoose';
import Post from '../models/Post.js';
import { verifyAdmin, verifyToken } from '../utils/verifyToken.js';
import { runtimePosts, makePost } from '../data/runtimeStore.js';

const router = Router();

const runtimeEngagement = new Map();

const seedComments = {
  'digital-governance-gap': [
    { _id: 'post-c1', userId: 'reader-1', userName: 'Tendai K.', avatar: 'TK', text: 'This framing of institutional data blindness is painfully accurate.', createdAt: '2025-11-12T10:30:00.000Z', likes: 4 },
    { _id: 'post-c2', userId: 'reader-2', userName: 'Rudo M.', avatar: 'RM', text: 'The distinction between data and information is exactly what our committees keep missing.', createdAt: '2025-11-10T08:15:00.000Z', likes: 2 },
  ],
  'mern-scale-lecturepulse': [
    { _id: 'post-c3', userId: 'reader-3', userName: 'Jane M.', avatar: 'JM', text: 'The production notes are useful. I would love a follow-up on monitoring.', createdAt: '2025-10-30T14:20:00.000Z', likes: 3 },
    { _id: 'post-c4', userId: 'reader-4', userName: 'Test User', avatar: 'TU', text: 'This feels much closer to real deployment than most MERN tutorials.', createdAt: '2025-10-28T12:00:00.000Z', likes: 1 },
  ],
};

const avatarFromName = (name = 'Reader') => String(name).split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase() || 'BL';

function getPostBySlug(slug) {
  return runtimePosts.find((item) => item.slug === slug);
}

function getEngagement(slug) {
  if (!runtimeEngagement.has(slug)) {
    const post = getPostBySlug(slug) || {};
    runtimeEngagement.set(slug, {
      likes: Number(post.likes || 0),
      likedBy: [],
      comments: (seedComments[slug] || []).map((comment) => ({ ...comment })),
    });
  }
  return runtimeEngagement.get(slug);
}


router.get('/', async (req, res) => {
  const limit = Number.parseInt(req.query.limit, 10) || 100;
  const status = req.query.status || 'published';

  if (mongoose.connection.readyState !== 1) {
    const posts = runtimePosts.filter((post) => !status || post.status === status).slice(0, limit);
    return res.json({ posts });
  }

  try {
    const query = status ? { status } : {};
    const posts = await Post.find(query).sort({ createdAt: -1 }).limit(limit);
    res.json({ posts: posts.length ? posts : runtimePosts.slice(0, limit) });
  } catch (err) {
    console.error('Blog fallback:', err.message);
    res.json({ posts: runtimePosts.slice(0, limit) });
  }
});

router.get('/all', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    return res.json({ posts: runtimePosts });
  }

  try {
    const posts = await Post.find().sort({ createdAt: -1 });
    res.json({ posts });
  } catch (err) {
    res.status(500).json({ message: 'Error fetching all posts' });
  }
});


router.get('/:slug/engagement', async (req, res) => {
  const post = getPostBySlug(req.params.slug);
  if (mongoose.connection.readyState !== 1 && !post) return res.status(404).json({ message: 'Post not found' });
  const state = getEngagement(req.params.slug);
  const userId = req.query.userId || '';
  res.json({
    likes: state.likes,
    liked: userId ? state.likedBy.includes(userId) : false,
    comments: state.comments,
    commentCount: state.comments.length,
  });
});

router.post('/:slug/like', verifyToken, async (req, res) => {
  const state = getEngagement(req.params.slug);
  const userId = String(req.user.id);
  const index = state.likedBy.indexOf(userId);
  const liked = index === -1;
  if (liked) {
    state.likedBy.push(userId);
    state.likes += 1;
  } else {
    state.likedBy.splice(index, 1);
    state.likes = Math.max(0, state.likes - 1);
  }

  if (mongoose.connection.readyState === 1) {
    await Post.findOneAndUpdate({ slug: req.params.slug }, { $set: { likes: state.likes } }).catch(() => {});
  }

  res.json({ likes: state.likes, liked });
});

router.post('/:slug/comments', verifyToken, async (req, res) => {
  const text = String(req.body.text || '').trim();
  if (!text) return res.status(400).json({ message: 'Comment text is required' });
  if (text.length > 1000) return res.status(400).json({ message: 'Comment is too long' });

  const state = getEngagement(req.params.slug);
  const userName = String(req.body.userName || req.body.name || 'Brian Lupao').trim();
  const comment = {
    _id: `comment-${Date.now()}`,
    userId: String(req.user.id),
    userName,
    avatar: avatarFromName(userName),
    text,
    createdAt: new Date().toISOString(),
    likes: 0,
  };
  state.comments.unshift(comment);
  res.status(201).json({ comment, commentCount: state.comments.length });
});

router.delete('/:slug/comments/:commentId', verifyToken, async (req, res) => {
  const state = getEngagement(req.params.slug);
  const index = state.comments.findIndex((comment) => comment._id === req.params.commentId);
  if (index === -1) return res.status(404).json({ message: 'Comment not found' });
  const comment = state.comments[index];
  if (comment.userId !== String(req.user.id) && !req.user.isAdmin) {
    return res.status(403).json({ message: 'You can only delete your own comments' });
  }
  state.comments.splice(index, 1);
  res.json({ message: 'Comment deleted', commentCount: state.comments.length });
});

router.get('/:slug', async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const post = runtimePosts.find((item) => item.slug === req.params.slug);
    if (!post) return res.status(404).json({ message: 'Post not found' });
    return res.json(post);
  }

  try {
    const post = await Post.findOne({ slug: req.params.slug });
    if (!post) {
      return res.status(404).json({ message: 'Post not found' });
    }
    res.json(post);
  } catch (err) {
    res.status(500).json({ message: 'Error fetching post' });
  }
});

router.post('/', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const candidate = makePost(req.body);
    if (runtimePosts.some((post) => post.slug === candidate.slug)) {
      return res.status(409).json({ message: 'A post with this slug already exists' });
    }
    const created = { ...candidate, _id: `post-${Date.now()}` };
    runtimePosts.unshift(created);
    return res.status(201).json(created);
  }

  try {
    const newPost = new Post({ ...req.body, author: req.user?.id });
    const savedPost = await newPost.save();
    res.status(201).json(savedPost);
  } catch (err) {
    res.status(400).json({ message: err.message || 'Error creating post' });
  }
});

router.put('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimePosts.findIndex((post) => post._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Post not found' });
    const candidate = makePost(req.body, runtimePosts[index]);
    const duplicate = runtimePosts.some((post) => post._id !== req.params.id && post.slug === candidate.slug);
    if (duplicate) return res.status(409).json({ message: 'A post with this slug already exists' });
    runtimePosts[index] = candidate;
    return res.json(runtimePosts[index]);
  }

  try {
    const updatedPost = await Post.findByIdAndUpdate(
      req.params.id,
      req.body,
      { new: true, runValidators: true }
    );
    if (!updatedPost) return res.status(404).json({ message: 'Post not found' });
    res.json(updatedPost);
  } catch (err) {
    res.status(400).json({ message: err.message || 'Error updating post' });
  }
});

router.delete('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimePosts.findIndex((post) => post._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Post not found' });
    runtimePosts.splice(index, 1);
    return res.json({ message: 'Post deleted' });
  }

  try {
    const deletedPost = await Post.findByIdAndDelete(req.params.id);
    if (!deletedPost) return res.status(404).json({ message: 'Post not found' });
    res.json({ message: 'Post deleted' });
  } catch (err) {
    res.status(500).json({ message: 'Error deleting post' });
  }
});

export default router;