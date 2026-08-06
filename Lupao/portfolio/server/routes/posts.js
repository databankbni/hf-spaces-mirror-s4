import { Router } from 'express';
import mongoose from 'mongoose';
import { fallbackPosts } from '../data/fallbackPortfolioData.js';

const router = Router();

router.get('/', async (req, res) => {
  const limit = Number.parseInt(req.query.limit, 10) || 100;
  const status = req.query.status || 'published';

  if (mongoose.connection.readyState !== 1) {
    const posts = fallbackPosts.filter((post) => !status || post.status === status).slice(0, limit);
    return res.json({ posts });
  }

  try {
    const { default: Post } = await import('../models/Post.js');
    const query = status ? { status } : {};
    const posts = await Post.find(query).sort({ createdAt: -1 }).limit(limit);
    res.json({ posts });
  } catch (err) {
    console.error('Posts fallback:', err.message);
    const posts = fallbackPosts.filter((post) => !status || post.status === status).slice(0, limit);
    res.json({ posts });
  }
});

export default router;