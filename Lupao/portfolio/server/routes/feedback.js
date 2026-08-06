import { Router } from 'express';
import mongoose from 'mongoose';
import Feedback from '../models/Feedback.js';
import { verifyAdmin, verifyToken } from '../utils/verifyToken.js';

const router = Router();
const runtimeFeedback = [];

router.get('/', verifyAdmin, async (req, res) => {
  try {
    const status = req.query.status || 'all';
    if (mongoose.connection.readyState !== 1) {
      const feedback = status === 'all' ? runtimeFeedback : runtimeFeedback.filter((item) => item.status === status);
      return res.json({ feedback, success: true });
    }
    const query = status === 'all' ? {} : { status };
    const feedback = await Feedback.find(query).sort({ createdAt: -1 });
    res.json({ feedback, success: true });
  } catch (err) {
    res.status(500).json({ message: err.message || 'Failed to fetch feedback', success: false });
  }
});

router.get('/user/:userId', verifyToken, async (req, res) => {
  if (String(req.user.id) !== String(req.params.userId) && !req.user.isAdmin) {
    return res.status(403).json({ message: 'Forbidden', success: false });
  }
  if (mongoose.connection.readyState !== 1) {
    return res.json({ feedback: runtimeFeedback.filter((item) => String(item.submittedBy) === String(req.params.userId)), success: true });
  }
  const feedback = await Feedback.find({ submittedBy: req.params.userId }).sort({ createdAt: -1 }).catch(() => []);
  res.json({ feedback, success: true });
});

router.post('/', verifyToken, async (req, res) => {
  try {
    const subject = String(req.body.subject || '').trim();
    const message = String(req.body.message || '').trim();
    const type = String(req.body.type || 'General feedback').trim();
    if (!subject) return res.status(400).json({ message: 'Subject is required', success: false });
    if (mongoose.connection.readyState !== 1) {
      const item = { _id: 'feedback-' + Date.now(), subject, message, type, status: 'open', submittedBy: req.user.id, createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() };
      runtimeFeedback.unshift(item);
      return res.status(201).json({ feedback: item, success: true });
    }
    const item = await Feedback.create({ subject, message, type, submittedBy: req.user.id });
    res.status(201).json({ feedback: item, success: true });
  } catch (err) {
    res.status(400).json({ message: err.message || 'Failed to create feedback', success: false });
  }
});

async function updateStatus(req, res) {
  try {
    const status = String(req.body.status || '').trim().toLowerCase();
    if (!['open', 'in progress', 'resolved'].includes(status)) return res.status(400).json({ message: 'Invalid feedback status', success: false });
    if (mongoose.connection.readyState !== 1) {
      const item = runtimeFeedback.find((entry) => entry._id === req.params.id);
      if (!item) return res.status(404).json({ message: 'Feedback not found', success: false });
      item.status = status;
      item.updatedAt = new Date().toISOString();
      return res.json({ feedback: item, success: true });
    }
    const item = await Feedback.findByIdAndUpdate(req.params.id, { status }, { new: true });
    if (!item) return res.status(404).json({ message: 'Feedback not found', success: false });
    res.json({ feedback: item, success: true });
  } catch (err) {
    res.status(400).json({ message: err.message || 'Failed to update feedback', success: false });
  }
}

router.patch('/:id/status', verifyAdmin, updateStatus);
router.put('/:id/status', verifyAdmin, updateStatus);

router.delete('/:id', verifyAdmin, async (req, res) => {
  try {
    if (mongoose.connection.readyState !== 1) {
      const index = runtimeFeedback.findIndex((entry) => entry._id === req.params.id);
      if (index === -1) return res.status(404).json({ message: 'Feedback not found', success: false });
      runtimeFeedback.splice(index, 1);
      return res.json({ message: 'Feedback deleted', success: true });
    }
    const item = await Feedback.findByIdAndDelete(req.params.id);
    if (!item) return res.status(404).json({ message: 'Feedback not found', success: false });
    res.json({ message: 'Feedback deleted', success: true });
  } catch (err) {
    res.status(500).json({ message: err.message || 'Failed to delete feedback', success: false });
  }
});

export default router;
