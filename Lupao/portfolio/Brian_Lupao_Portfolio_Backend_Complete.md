# BRIAN LUPAO PORTFOLIO — COMPLETE BACKEND FILES
# All 11 missing server files, written in full. Copy each one exactly.
# CommonJS only. No ESM. No placeholders. No TODOs.
# ═══════════════════════════════════════════════════════════════════════

---

## FILE 1 — server/controllers/commentController.js

```js
const Comment = require('../models/commentsModel');

// GET /api/comment  (admin only)
exports.getComments = async (req, res, next) => {
  try {
    const { status = 'all', page = 1, limit = 20 } = req.query;
    const filter = status !== 'all' ? { status } : {};
    const skip = (parseInt(page) - 1) * parseInt(limit);

    const [comments, total] = await Promise.all([
      Comment.find(filter)
        .populate('post', 'title slug')
        .populate('author', 'email')
        .sort({ createdAt: -1 })
        .skip(skip)
        .limit(parseInt(limit)),
      Comment.countDocuments(filter),
    ]);

    res.json({
      success: true,
      comments,
      pagination: {
        total,
        page: parseInt(page),
        pages: Math.ceil(total / parseInt(limit)),
        limit: parseInt(limit),
      },
    });
  } catch (err) {
    next(err);
  }
};

// POST /api/comment  (any logged-in user)
exports.createComment = async (req, res, next) => {
  try {
    const { post, content } = req.body;
    if (!post || !content || !content.trim()) {
      return res.status(400).json({ success: false, message: 'post and content are required' });
    }
    const comment = await Comment.create({
      post,
      author: req.user.id,
      text: content.trim(),
      status: 'pending',
    });
    res.status(201).json({ success: true, comment });
  } catch (err) {
    next(err);
  }
};

// GET /api/comment/post/:postId  (public — approved only)
exports.getPostComments = async (req, res, next) => {
  try {
    const comments = await Comment.find({
      post: req.params.postId,
      status: 'approved',
    })
      .populate('author', 'email')
      .sort({ createdAt: 1 });

    res.json({ success: true, comments });
  } catch (err) {
    next(err);
  }
};

// PATCH /api/comment/:id/approve  (admin only)
exports.approveComment = async (req, res, next) => {
  try {
    const comment = await Comment.findByIdAndUpdate(
      req.params.id,
      { status: 'approved' },
      { new: true }
    );
    if (!comment) return res.status(404).json({ success: false, message: 'Comment not found' });
    res.json({ success: true, comment });
  } catch (err) {
    next(err);
  }
};

// DELETE /api/comment/:id  (admin only)
exports.deleteComment = async (req, res, next) => {
  try {
    const comment = await Comment.findByIdAndDelete(req.params.id);
    if (!comment) return res.status(404).json({ success: false, message: 'Comment not found' });
    res.json({ success: true, message: 'Comment deleted' });
  } catch (err) {
    next(err);
  }
};
```

---

## FILE 2 — server/routers/commentRouter.js

```js
const express = require('express');
const router = express.Router();
const { identifier, requireAdmin } = require('../middlewares/identification');
const {
  getComments,
  createComment,
  getPostComments,
  approveComment,
  deleteComment,
} = require('../controllers/commentController');

router.get('/', identifier, requireAdmin, getComments);
router.post('/', identifier, createComment);
router.get('/post/:postId', getPostComments);
router.patch('/:id/approve', identifier, requireAdmin, approveComment);
router.delete('/:id', identifier, requireAdmin, deleteComment);

module.exports = router;
```

---

## FILE 3 — server/controllers/bookingController.js

```js
const Booking = require('../models/bookingsModel');

// GET /api/bookings  (admin only)
exports.getBookings = async (req, res, next) => {
  try {
    const { status = 'all' } = req.query;
    const filter = status !== 'all' ? { status } : {};

    const bookings = await Booking.find(filter).sort({ createdAt: -1 });
    res.json({ success: true, bookings });
  } catch (err) {
    next(err);
  }
};

// POST /api/bookings  (public — no auth)
exports.createBooking = async (req, res, next) => {
  try {
    const { name, email, description, date } = req.body;
    if (!name || !email || !description) {
      return res.status(400).json({ success: false, message: 'name, email, and description are required' });
    }
    const booking = await Booking.create({
      name: name.trim(),
      email: email.trim().toLowerCase(),
      description: description.trim(),
      date: date ? new Date(date) : new Date(),
      status: 'pending',
    });
    res.status(201).json({ success: true, booking });
  } catch (err) {
    next(err);
  }
};

// PATCH /api/bookings/:id/status  (admin only)
exports.updateBookingStatus = async (req, res, next) => {
  try {
    const { status } = req.body;
    const allowed = ['pending', 'approved', 'declined'];
    if (!allowed.includes(status)) {
      return res.status(400).json({ success: false, message: `status must be one of: ${allowed.join(', ')}` });
    }
    const booking = await Booking.findByIdAndUpdate(
      req.params.id,
      { status },
      { new: true }
    );
    if (!booking) return res.status(404).json({ success: false, message: 'Booking not found' });
    res.json({ success: true, booking });
  } catch (err) {
    next(err);
  }
};

// DELETE /api/bookings/:id  (admin only)
exports.deleteBooking = async (req, res, next) => {
  try {
    const booking = await Booking.findByIdAndDelete(req.params.id);
    if (!booking) return res.status(404).json({ success: false, message: 'Booking not found' });
    res.json({ success: true, message: 'Booking deleted' });
  } catch (err) {
    next(err);
  }
};
```

---

## FILE 4 — server/routers/bookingRouter.js

```js
const express = require('express');
const router = express.Router();
const { identifier, requireAdmin } = require('../middlewares/identification');
const {
  getBookings,
  createBooking,
  updateBookingStatus,
  deleteBooking,
} = require('../controllers/bookingController');

router.get('/', identifier, requireAdmin, getBookings);
router.post('/', createBooking);                                         // public
router.patch('/:id/status', identifier, requireAdmin, updateBookingStatus);
router.delete('/:id', identifier, requireAdmin, deleteBooking);

module.exports = router;
```

---

## FILE 5 — server/controllers/feedbackController.js

```js
const Feedback = require('../models/feedbackModel');

const VALID_TYPES = [
  'General feedback',
  'Technical issue',
  'Collaboration request',
  'Welfare / support',
];

const VALID_STATUSES = ['open', 'in progress', 'resolved'];

// GET /api/feedback  (admin only)
exports.getFeedback = async (req, res, next) => {
  try {
    const { status = 'all' } = req.query;
    const filter = status !== 'all' ? { status } : {};

    const feedback = await Feedback.find(filter)
      .populate('user', 'email')
      .sort({ createdAt: -1 });

    res.json({ success: true, feedback });
  } catch (err) {
    next(err);
  }
};

// POST /api/feedback  (logged-in user)
exports.createFeedback = async (req, res, next) => {
  try {
    const { subject, type, message } = req.body;
    if (!subject || !subject.trim()) {
      return res.status(400).json({ success: false, message: 'subject is required' });
    }
    if (type && !VALID_TYPES.includes(type)) {
      return res.status(400).json({ success: false, message: `type must be one of: ${VALID_TYPES.join(', ')}` });
    }
    const feedback = await Feedback.create({
      subject: subject.trim(),
      type: type || VALID_TYPES[0],
      message: message ? message.trim() : '',
      status: 'open',
      user: req.user.id,
    });
    res.status(201).json({ success: true, feedback });
  } catch (err) {
    next(err);
  }
};

// PATCH /api/feedback/:id/status  (admin only)
exports.updateFeedbackStatus = async (req, res, next) => {
  try {
    const { status } = req.body;
    if (!VALID_STATUSES.includes(status)) {
      return res.status(400).json({ success: false, message: `status must be one of: ${VALID_STATUSES.join(', ')}` });
    }
    const feedback = await Feedback.findByIdAndUpdate(
      req.params.id,
      { status },
      { new: true }
    );
    if (!feedback) return res.status(404).json({ success: false, message: 'Feedback not found' });
    res.json({ success: true, feedback });
  } catch (err) {
    next(err);
  }
};

// DELETE /api/feedback/:id  (admin only)
exports.deleteFeedback = async (req, res, next) => {
  try {
    const feedback = await Feedback.findByIdAndDelete(req.params.id);
    if (!feedback) return res.status(404).json({ success: false, message: 'Feedback not found' });
    res.json({ success: true, message: 'Feedback deleted' });
  } catch (err) {
    next(err);
  }
};
```

---

## FILE 6 — server/routers/feedbackRouter.js

```js
const express = require('express');
const router = express.Router();
const { identifier, requireAdmin } = require('../middlewares/identification');
const {
  getFeedback,
  createFeedback,
  updateFeedbackStatus,
  deleteFeedback,
} = require('../controllers/feedbackController');

router.get('/', identifier, requireAdmin, getFeedback);
router.post('/', identifier, createFeedback);
router.patch('/:id/status', identifier, requireAdmin, updateFeedbackStatus);
router.delete('/:id', identifier, requireAdmin, deleteFeedback);

module.exports = router;
```

---

## FILE 7 — server/controllers/faqController.js

```js
const FAQ = require('../models/faqModel');

const VALID_CATEGORIES = ['General', 'Research', 'Collaborations', 'Technical'];

// GET /api/faq  (public)
exports.getFAQs = async (req, res, next) => {
  try {
    const faqs = await FAQ.find().sort({ order: 1, createdAt: 1 });
    res.json({ success: true, faqs });
  } catch (err) {
    next(err);
  }
};

// POST /api/faq  (admin only)
exports.createFAQ = async (req, res, next) => {
  try {
    const { question, answer, category, order } = req.body;
    if (!question || !question.trim()) {
      return res.status(400).json({ success: false, message: 'question is required' });
    }
    if (!answer || !answer.trim()) {
      return res.status(400).json({ success: false, message: 'answer is required' });
    }
    if (category && !VALID_CATEGORIES.includes(category)) {
      return res.status(400).json({ success: false, message: `category must be one of: ${VALID_CATEGORIES.join(', ')}` });
    }

    // Auto-assign order if not provided
    let nextOrder = order;
    if (nextOrder === undefined || nextOrder === null) {
      const last = await FAQ.findOne().sort({ order: -1 });
      nextOrder = last ? last.order + 1 : 0;
    }

    const faq = await FAQ.create({
      question: question.trim(),
      answer: answer.trim(),
      category: category || 'General',
      order: nextOrder,
    });
    res.status(201).json({ success: true, faq });
  } catch (err) {
    next(err);
  }
};

// PUT /api/faq/:id  (admin only)
exports.updateFAQ = async (req, res, next) => {
  try {
    const { question, answer, category, order } = req.body;
    const update = {};
    if (question !== undefined) update.question = question.trim();
    if (answer !== undefined) update.answer = answer.trim();
    if (category !== undefined) {
      if (!VALID_CATEGORIES.includes(category)) {
        return res.status(400).json({ success: false, message: `category must be one of: ${VALID_CATEGORIES.join(', ')}` });
      }
      update.category = category;
    }
    if (order !== undefined) update.order = order;

    const faq = await FAQ.findByIdAndUpdate(req.params.id, update, { new: true, runValidators: true });
    if (!faq) return res.status(404).json({ success: false, message: 'FAQ not found' });
    res.json({ success: true, faq });
  } catch (err) {
    next(err);
  }
};

// DELETE /api/faq/:id  (admin only)
exports.deleteFAQ = async (req, res, next) => {
  try {
    const faq = await FAQ.findByIdAndDelete(req.params.id);
    if (!faq) return res.status(404).json({ success: false, message: 'FAQ deleted' });
    res.json({ success: true, message: 'FAQ deleted' });
  } catch (err) {
    next(err);
  }
};
```

---

## FILE 8 — server/routers/faqRouter.js

```js
const express = require('express');
const router = express.Router();
const { identifier, requireAdmin } = require('../middlewares/identification');
const { getFAQs, createFAQ, updateFAQ, deleteFAQ } = require('../controllers/faqController');

router.get('/', getFAQs);                                          // public
router.post('/', identifier, requireAdmin, createFAQ);
router.put('/:id', identifier, requireAdmin, updateFAQ);
router.delete('/:id', identifier, requireAdmin, deleteFAQ);

module.exports = router;
```

---

## FILE 9 — server/controllers/userController.js

```js
const User = require('../models/usersModel');

// GET /api/user  (admin only) — client filters on frontend, but support server-side too
exports.getUsers = async (req, res, next) => {
  try {
    const { role, page = 1, limit = 50 } = req.query;
    const filter = {};
    if (role && ['admin', 'viewer'].includes(role)) filter.role = role;

    const skip = (parseInt(page) - 1) * parseInt(limit);

    const [users, total] = await Promise.all([
      User.find(filter)
        .select('-password')
        .sort({ createdAt: -1 })
        .skip(skip)
        .limit(parseInt(limit)),
      User.countDocuments(filter),
    ]);

    res.json({
      success: true,
      users,
      pagination: {
        total,
        page: parseInt(page),
        pages: Math.ceil(total / parseInt(limit)),
        limit: parseInt(limit),
      },
    });
  } catch (err) {
    next(err);
  }
};

// PUT /api/user/me  (logged-in user — update own email)
exports.updateMe = async (req, res, next) => {
  try {
    const { email } = req.body;
    if (!email || !email.trim()) {
      return res.status(400).json({ success: false, message: 'email is required' });
    }
    // Basic email format check
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email.trim())) {
      return res.status(400).json({ success: false, message: 'Invalid email format' });
    }
    // Check not already taken by another user
    const existing = await User.findOne({ email: email.trim().toLowerCase(), _id: { $ne: req.user.id } });
    if (existing) {
      return res.status(409).json({ success: false, message: 'Email already in use' });
    }
    const user = await User.findByIdAndUpdate(
      req.user.id,
      { email: email.trim().toLowerCase() },
      { new: true }
    ).select('-password');
    if (!user) return res.status(404).json({ success: false, message: 'User not found' });
    res.json({ success: true, user });
  } catch (err) {
    next(err);
  }
};

// PATCH /api/user/:id/role  (admin only)
exports.updateRole = async (req, res, next) => {
  try {
    const { role } = req.body;
    if (!['admin', 'viewer'].includes(role)) {
      return res.status(400).json({ success: false, message: 'role must be admin or viewer' });
    }
    const user = await User.findByIdAndUpdate(
      req.params.id,
      { role },
      { new: true }
    ).select('-password');
    if (!user) return res.status(404).json({ success: false, message: 'User not found' });
    res.json({ success: true, user });
  } catch (err) {
    next(err);
  }
};

// DELETE /api/user/:id  (admin only — cannot delete self)
exports.deleteUser = async (req, res, next) => {
  try {
    if (req.user.id === req.params.id || req.user._id?.toString() === req.params.id) {
      return res.status(400).json({ success: false, message: 'You cannot delete your own account' });
    }
    const user = await User.findByIdAndDelete(req.params.id);
    if (!user) return res.status(404).json({ success: false, message: 'User not found' });
    res.json({ success: true, message: 'User deleted' });
  } catch (err) {
    next(err);
  }
};
```

---

## FILE 10 — server/routers/userRouter.js

```js
const express = require('express');
const router = express.Router();
const { identifier, requireAdmin } = require('../middlewares/identification');
const { getUsers, updateMe, updateRole, deleteUser } = require('../controllers/userController');

router.get('/', identifier, requireAdmin, getUsers);
router.put('/me', identifier, updateMe);
router.patch('/:id/role', identifier, requireAdmin, updateRole);
router.delete('/:id', identifier, requireAdmin, deleteUser);

module.exports = router;
```

---

## FILE 11 — server/routers/chatRouter.js

```js
const express = require('express');
const router = express.Router();

// Stub — real-time chat handled by Socket.io separately
router.get('/messages', (req, res) => {
  res.json({ success: true, messages: [] });
});

module.exports = router;
```

---

## VERIFY: server/index.js registration block (already exists — confirm it has all these)

```js
app.use('/api/auth',          require('./routers/authRouter'));
app.use('/api/posts',         require('./routers/postsRouter'));
app.use('/api/projects',      require('./routers/projectsRouter'));
app.use('/api/site-settings', require('./routers/siteSettingsRouter'));
app.use('/api/comment',       require('./routers/commentRouter'));     // singular
app.use('/api/bookings',      require('./routers/bookingRouter'));     // plural
app.use('/api/feedback',      require('./routers/feedbackRouter'));    // plural
app.use('/api/faq',           require('./routers/faqRouter'));         // singular
app.use('/api/user',          require('./routers/userRouter'));        // singular
app.use('/api/chat',          require('./routers/chatRouter'));        // stub
```

---

## CRITICAL NOTES — READ BEFORE RUNNING

### 1. commentsModel field names
The real `CommentsManager.jsx` uses `c.author` (string) and `c.text` (not `c.content`).
Make sure `commentsModel.js` has field `text` not `content`, and `author` points to User.

### 2. Auth dual-token check
`identifier` middleware must accept BOTH sources in this order:
1. `req.cookies.Authorization` — httpOnly cookie
2. `req.headers.authorization` split on space, take index 1 — Bearer header

### 3. Frontend auth shape — must be exact
```json
{ "token": "eyJ...", "user": { "_id": "...", "email": "...", "role": "admin" } }
```
`AuthContext` stores `data.token` in `localStorage('bl_token')` and `data.user` in `localStorage('bl_user')`.

### 4. CSS active class is `.active` not `.on`
Dashboard sidebar uses `className={\`dbl \${active ? 'active' : ''}\`}` — the CSS must define `.dbl.active` not `.dbl.on`.

### 5. useReveal adds `.visible` not `.vis`
The hook does `el.classList.add('visible')`. The CSS is `.rv.visible { opacity:1; transform:none }`.

### 6. usePageTheme targets `<html>` not `<body>`
`document.documentElement.setAttribute('data-page', page)` — CSS selectors are `html[data-page="x"]`.

### 7. Bookings default filter is `pending`
`BookingsManager` initialises `const [filter, setFilter] = useState('pending')` — so the first load hits `GET /api/bookings?status=pending`.

### 8. Users — no server-side search
`UsersManager` sends `GET /api/user` with no params and filters client-side. The controller still accepts `?role` and `?page` for future use but must work with zero params.

### 9. SiteSettings PUT shape
`SiteSettingsEditor` calls `api.put('/site-settings', { [section]: value })` where `section` is one key (e.g. `'heroSlides'`, `'about'`, `'now'`). The controller merges that key only into the singleton.

### 10. Feedback statuses
FeedbackTracker uses statuses: `'open'` (default), `'in progress'`, `'resolved'`.
FeedbackModel enum must include the space: `'in progress'` not `'inprogress'`.

---

## WHAT TO DO — STEP BY STEP

1. Create each file above in the exact path shown
2. Confirm `server/index.js` has all 10 `app.use()` lines in the verify block
3. Check `server/models/commentsModel.js` — field should be `text` not `content`; if it says `content`, rename to `text` in the model AND update commentController accordingly
4. Run `npm run dev` from `server/` and confirm no `Cannot find module` errors
5. Test with Postman or curl: `POST /api/bookings` (public) should work without auth token
6. Test `GET /api/faq` (public) should return `{ success:true, faqs:[] }` before any FAQs added
7. Test `POST /api/auth/signin` returns `{ token, user: { _id, email, role } }` exactly
8. Open the frontend — dashboard tabs (Comments, Bookings, FAQs, Feedback, Users) should all load without 404 errors

