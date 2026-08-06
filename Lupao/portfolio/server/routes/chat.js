import { Router } from 'express';
import mongoose from 'mongoose';
import Faq from '../models/Faq.js';
import { verifyAdmin, verifyToken } from '../utils/verifyToken.js';

const router = Router();
const runtimeMessages = [];
const runtimeFeedback = [];
const defaultFaqs = [
  { question: 'How can I collaborate with Brian?', answer: 'Use the Contact page or book a consultation. Brian is open to system design, AI governance, research, and product development collaborations.', category: 'Collaborations' },
  { question: 'What systems has Brian built?', answer: 'Brian has built academic feedback, student welfare, health technology, governance, finance, and AI workflow systems, including AU LecturePulse and SSFWS.', category: 'Projects' },
  { question: 'Can I comment on blog posts?', answer: 'Yes. Sign in or create an account, then use the comment box below each article.', category: 'Blog' },
];

async function loadFaqs() {
  if (mongoose.connection.readyState !== 1) return defaultFaqs;
  const faqs = await Faq.find().sort({ order: 1, createdAt: -1 }).catch(() => []);
  return faqs.length ? faqs : defaultFaqs;
}

function matchReply(message, faqs) {
  const text = String(message || '').toLowerCase();
  let matched = null;
  for (const faq of faqs) {
    const words = String(faq.question || '').toLowerCase().split(/\s+/).filter((word) => word.length > 3);
    const hits = words.filter((word) => text.includes(word)).length;
    if (hits >= 2 || text.includes(String(faq.question || '').toLowerCase())) {
      matched = faq;
      break;
    }
  }
  if (matched) return { reply: matched.answer, category: matched.category || 'General', suggestions: [] };
  return {
    reply: "I'm Brian's portfolio assistant. I can help with his projects, research, leadership, blog, bookings, and collaboration options.",
    category: 'General',
    suggestions: faqs.slice(0, 3).map((faq) => faq.question),
  };
}

router.get('/faqs', async (req, res) => {
  const faqs = await loadFaqs();
  res.json(faqs.map(({ question, answer, category }) => ({ question, answer, category })));
});

router.post('/send', async (req, res) => {
  const message = String(req.body.message || '').trim();
  if (!message) return res.status(400).json({ message: 'Message is required' });
  const userId = req.body.userId || 'anonymous';
  const faqs = await loadFaqs();
  const result = matchReply(message, faqs);
  runtimeMessages.push({ _id: 'chat-' + Date.now(), userId, message, isAgent: false, createdAt: new Date().toISOString() });
  runtimeMessages.push({ _id: 'chat-' + Date.now() + '-reply', userId, message: result.reply, isAgent: true, createdAt: new Date().toISOString() });
  res.json(result);
});

router.post('/message', verifyToken, async (req, res) => {
  const message = String(req.body.message || '').trim();
  if (!message) return res.status(400).json({ message: 'Message is required' });
  const item = { _id: 'chat-' + Date.now(), userId: req.user.id, message, isAgent: Boolean(req.body.isAgent), createdAt: new Date().toISOString() };
  runtimeMessages.push(item);
  res.status(201).json({ success: true, message: item, chatMsg: item });
});

router.get('/stats', verifyAdmin, async (req, res) => {
  const userMessages = runtimeMessages.filter((item) => !item.isAgent);
  const grouped = userMessages.reduce((acc, item) => {
    acc[item.message] = acc[item.message] || [];
    acc[item.message].push(item._id);
    return acc;
  }, {});
  res.json({ stats: grouped, totalMessages: runtimeMessages.length, totalQuestions: userMessages.length });
});

router.delete('/stats', verifyAdmin, async (req, res) => {
  runtimeMessages.splice(0, runtimeMessages.length);
  runtimeFeedback.splice(0, runtimeFeedback.length);
  res.json({ success: true, message: 'Chat analytics cleared' });
});

router.post('/feedback', async (req, res) => {
  const item = { _id: 'chat-feedback-' + Date.now(), question: req.body.question || '', wasHelpful: Boolean(req.body.wasHelpful), userId: req.body.userId || null, createdAt: new Date().toISOString() };
  runtimeFeedback.push(item);
  res.status(201).json({ success: true, feedback: item });
});

router.get('/feedback/stats', verifyAdmin, async (req, res) => {
  const stats = runtimeFeedback.reduce((acc, item) => {
    const key = item.question || 'Unknown';
    acc[key] = acc[key] || { helpful: 0, notHelpful: 0 };
    if (item.wasHelpful) acc[key].helpful += 1;
    else acc[key].notHelpful += 1;
    return acc;
  }, {});
  res.json(Object.entries(stats).map(([question, counts]) => ({ question, ...counts })));
});

export default router;
