import { Router } from 'express';
import mongoose from 'mongoose';
import Publication from '../models/Publication.js';
import { verifyAdmin } from '../utils/verifyToken.js';
import { fallbackSettings } from '../data/fallbackPortfolioData.js';

const router = Router();
const runtimePublications = [...(fallbackSettings.publications || [])].map((item, index) => ({ ...item, _id: item._id || 'publication-' + (index + 1) }));

router.get('/', async (_req, res) => {
  try {
    if (mongoose.connection.readyState !== 1) return res.json({ publications: runtimePublications });
    const publications = await Publication.find().sort({ order: 1, year: -1 });
    res.json({ publications: publications.length ? publications : runtimePublications });
  } catch (err) {
    res.json({ publications: runtimePublications });
  }
});

router.post('/', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const publication = { _id: 'publication-' + Date.now(), ...req.body };
    runtimePublications.unshift(publication);
    return res.status(201).json({ publication });
  }
  const publication = await Publication.create(req.body);
  res.status(201).json({ publication });
});

router.put('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimePublications.findIndex((item) => item._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Publication not found' });
    runtimePublications[index] = { ...runtimePublications[index], ...req.body };
    return res.json({ publication: runtimePublications[index] });
  }
  const publication = await Publication.findByIdAndUpdate(req.params.id, req.body, { new: true, runValidators: true });
  if (!publication) return res.status(404).json({ message: 'Publication not found' });
  res.json({ publication });
});

router.delete('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimePublications.findIndex((item) => item._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Publication not found' });
    runtimePublications.splice(index, 1);
    return res.json({ message: 'Publication deleted' });
  }
  const publication = await Publication.findByIdAndDelete(req.params.id);
  if (!publication) return res.status(404).json({ message: 'Publication not found' });
  res.json({ message: 'Publication deleted' });
});

export default router;
