import { Router } from 'express';
import { verifyAdmin, verifyToken } from '../utils/verifyToken.js';

const router = Router();
const runtimeComments = [
  { _id: 'comment-seed-1', content: 'This portfolio now feels like a proper systems hub.', text: 'This portfolio now feels like a proper systems hub.', postId: 'digital-governance-gap', userId: 'reader-1', author: 'Tendai K.', status: 'approved', numberOfLikes: 4, createdAt: '2025-11-12T10:30:00.000Z', updatedAt: '2025-11-12T10:30:00.000Z' },
  { _id: 'comment-seed-2', content: 'Would love more detail on the LecturePulse AI layer.', text: 'Would love more detail on the LecturePulse AI layer.', postId: 'mern-scale-lecturepulse', userId: 'reader-2', author: 'Rudo M.', status: 'pending', numberOfLikes: 2, createdAt: '2025-11-10T08:15:00.000Z', updatedAt: '2025-11-10T08:15:00.000Z' },
];

router.get('/', verifyAdmin, (req, res) => {
  const status = req.query.status || 'all';
  const comments = status === 'all' ? runtimeComments : runtimeComments.filter((item) => item.status === status);
  res.json({ comments, totalComments: comments.length, lastMonthComments: comments.length });
});

router.get('/getcomments', verifyAdmin, (req, res) => {
  const startIndex = Number.parseInt(req.query.startIndex, 10) || 0;
  const limit = Number.parseInt(req.query.limit, 10) || 9;
  const comments = runtimeComments.slice(startIndex, startIndex + limit);
  res.json({ comments, totalComments: runtimeComments.length, lastMonthComments: runtimeComments.length });
});

router.post('/', verifyToken, (req, res) => {
  const content = String(req.body.content || req.body.text || '').trim();
  if (!content) return res.status(400).json({ message: 'Comment content is required' });
  const comment = { _id: 'comment-' + Date.now(), content, text: content, postId: req.body.postId || req.body.post || 'general', userId: req.user.id, author: req.body.author || req.body.userName || 'Reader', status: 'pending', numberOfLikes: 0, createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() };
  runtimeComments.unshift(comment);
  res.status(201).json(comment);
});

router.patch('/:id/approve', verifyAdmin, (req, res) => {
  const comment = runtimeComments.find((item) => item._id === req.params.id);
  if (!comment) return res.status(404).json({ message: 'Comment not found' });
  comment.status = 'approved';
  comment.updatedAt = new Date().toISOString();
  res.json({ comment });
});

function deleteComment(req, res) {
  const index = runtimeComments.findIndex((item) => item._id === req.params.id || item._id === req.params.commentId);
  if (index === -1) return res.status(404).json({ message: 'Comment not found' });
  runtimeComments.splice(index, 1);
  res.json({ message: 'Comment deleted' });
}

router.delete('/:id', verifyAdmin, deleteComment);
router.delete('/deleteComment/:commentId', verifyAdmin, deleteComment);

export default router;
