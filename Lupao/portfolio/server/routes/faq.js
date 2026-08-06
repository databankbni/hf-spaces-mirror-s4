import { Router } from 'express';
import mongoose from 'mongoose';
import Faq from '../models/Faq.js';
import { verifyAdmin } from '../utils/verifyToken.js';

const router = Router();
const runtimeFaqs = [
  { _id: 'faq-1', question: 'How can I collaborate with Brian?', answer: 'Use the contact page or book a consultation with a short project description.', category: 'Collaborations', order: 1 },
  { _id: 'faq-2', question: 'Can I comment on blog posts?', answer: 'Yes. Create an account or sign in, then use the comment box under each article.', category: 'General', order: 2 },
];

router.get('/', async (_req, res) => {
  try {
    if (mongoose.connection.readyState !== 1) return res.json({ faqs: runtimeFaqs });
    const faqs = await Faq.find().sort({ order: 1, createdAt: -1 });
    res.json({ faqs: faqs.length ? faqs : runtimeFaqs });
  } catch (err) {
    res.json({ faqs: runtimeFaqs });
  }
});

router.post('/', verifyAdmin, async (req, res) => {
  const question = String(req.body.question || '').trim();
  const answer = String(req.body.answer || '').trim();
  const category = String(req.body.category || 'General').trim();
  const order = Number(req.body.order || 0);
  if (!question || !answer) return res.status(400).json({ message: 'Question and answer are required' });
  if (mongoose.connection.readyState !== 1) {
    const faq = { _id: 'faq-' + Date.now(), question, answer, category, order };
    runtimeFaqs.push(faq);
    return res.status(201).json({ faq });
  }
  const faq = await Faq.create({ question, answer, category, order });
  res.status(201).json({ faq });
});

router.put('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimeFaqs.findIndex((item) => item._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'FAQ not found' });
    runtimeFaqs[index] = { ...runtimeFaqs[index], ...req.body };
    return res.json({ faq: runtimeFaqs[index] });
  }
  const faq = await Faq.findByIdAndUpdate(req.params.id, req.body, { new: true, runValidators: true });
  if (!faq) return res.status(404).json({ message: 'FAQ not found' });
  res.json({ faq });
});

router.delete('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimeFaqs.findIndex((item) => item._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'FAQ not found' });
    runtimeFaqs.splice(index, 1);
    return res.json({ message: 'FAQ deleted' });
  }
  const faq = await Faq.findByIdAndDelete(req.params.id);
  if (!faq) return res.status(404).json({ message: 'FAQ not found' });
  res.json({ message: 'FAQ deleted' });
});

export default router;
