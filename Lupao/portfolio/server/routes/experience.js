import { Router } from 'express';
import mongoose from 'mongoose';
import Experience from '../models/experienceModel.js';
import { verifyAdmin } from '../utils/verifyToken.js';
import { runtimeExperiences, makeExperience } from '../data/runtimeStore.js';

const router = Router();

router.get('/', async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    return res.json({ experiences: runtimeExperiences });
  }

  try {
    const experiences = await Experience.find().sort({ startDate: -1, order: 1 });
    res.json({ experiences: experiences.length ? experiences : runtimeExperiences });
  } catch (err) {
    console.error('Experience fallback:', err.message);
    res.json({ experiences: runtimeExperiences });
  }
});

router.post('/', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const created = { ...makeExperience(req.body), _id: `experience-${Date.now()}` };
    runtimeExperiences.unshift(created);
    return res.status(201).json(created);
  }

  try {
    const experience = new Experience(req.body);
    await experience.save();
    res.status(201).json(experience);
  } catch (err) {
    res.status(400).json({ error: err.message });
  }
});

router.put('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimeExperiences.findIndex((experience) => experience._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Experience not found' });
    runtimeExperiences[index] = makeExperience(req.body, runtimeExperiences[index]);
    return res.json(runtimeExperiences[index]);
  }

  try {
    const experience = await Experience.findByIdAndUpdate(req.params.id, req.body, { new: true });
    if (!experience) return res.status(404).json({ message: 'Experience not found' });
    res.json(experience);
  } catch (err) {
    res.status(400).json({ error: err.message });
  }
});

router.delete('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimeExperiences.findIndex((experience) => experience._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Experience not found' });
    runtimeExperiences.splice(index, 1);
    return res.json({ message: 'Experience deleted successfully' });
  }

  try {
    const experience = await Experience.findByIdAndDelete(req.params.id);
    if (!experience) return res.status(404).json({ message: 'Experience not found' });
    res.json({ message: 'Experience deleted successfully' });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

export default router;