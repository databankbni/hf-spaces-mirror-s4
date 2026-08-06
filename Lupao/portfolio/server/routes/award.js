import { Router } from 'express';
import mongoose from 'mongoose';
import Award from '../models/awardModel.js';
import { verifyAdmin } from '../utils/verifyToken.js';
import { fallbackSettings } from '../data/fallbackPortfolioData.js';

const router = Router();
const fallbackAwards = fallbackSettings.awards || [];

router.get('/', async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    return res.json({ awards: fallbackAwards });
  }

  try {
    const awards = await Award.find().sort({ order: 1, year: -1 });
    res.json({ awards: awards.length ? awards : fallbackAwards });
  } catch (err) {
    console.error('Award fallback:', err.message);
    res.json({ awards: fallbackAwards });
  }
});

router.post('/', verifyAdmin, async (req, res) => {
  try {
    const award = new Award(req.body);
    await award.save();
    res.status(201).json(award);
  } catch (err) {
    res.status(400).json({ error: err.message });
  }
});

router.put('/:id', verifyAdmin, async (req, res) => {
  try {
    const award = await Award.findByIdAndUpdate(req.params.id, req.body, { new: true });
    if (!award) return res.status(404).json({ message: 'Award not found' });
    res.json(award);
  } catch (err) {
    res.status(400).json({ error: err.message });
  }
});

router.delete('/:id', verifyAdmin, async (req, res) => {
  try {
    const award = await Award.findByIdAndDelete(req.params.id);
    if (!award) return res.status(404).json({ message: 'Award not found' });
    res.json({ message: 'Award deleted successfully' });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

export default router;