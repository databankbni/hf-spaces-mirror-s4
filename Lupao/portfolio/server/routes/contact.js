import { Router } from 'express';
import mongoose from 'mongoose';
import ContactMessage from '../models/ContactMessage.js';
import { verifyAdmin } from '../utils/verifyToken.js';

const router = Router();

// Public endpoint to submit a contact message
router.post('/', async (req, res) => {
  try {
    const { name, email, message } = req.body;
    if (!name || !email || !message) {
      return res.status(400).json({ message: 'Name, email, and message are required' });
    }
    if (mongoose.connection.readyState !== 1) {
      return res.status(202).json({
        message: 'Contact message accepted in demo mode',
        data: { name, email, message, demo: true, createdAt: new Date().toISOString() }
      });
    }
    const newMsg = new ContactMessage({ name, email, message });
    const saved = await newMsg.save();
    res.status(201).json({ message: 'Contact message saved', data: saved });
  } catch (err) {
    console.error('Contact save error:', err);
    res.status(500).json({ message: 'Failed to save contact message' });
  }
});

// Admin only: list all contact messages
router.get('/', verifyAdmin, async (req, res) => {
  try {
    if (mongoose.connection.readyState !== 1) {
      return res.json({ messages: [] });
    }
    const msgs = await ContactMessage.find().sort({ createdAt: -1 });
    res.json({ messages: msgs });
  } catch (err) {
    console.error('Contact fetch error:', err);
    res.status(500).json({ message: 'Failed to fetch messages' });
  }
});

export default router;
