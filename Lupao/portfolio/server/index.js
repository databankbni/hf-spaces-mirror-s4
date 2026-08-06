// server/index.js
import './config/env.js';
import express from 'express';
import cors from 'cors';
import mongoose from 'mongoose';
import session from 'express-session';
import passport from 'passport';
import path from 'path';
import { fileURLToPath } from 'url';
import './config/passport.js';
import authRouter from './routes/auth.js';
import blogRouter from './routes/blog.js';
import awardRouter from './routes/award.js';
import experienceRouter from './routes/experience.js';
import projectRouter from './routes/project.js';
import contactRouter from './routes/contact.js';
import siteSettingsRouter from './routes/siteSettings.js';
import postsRouter from './routes/posts.js';
import bookingsRouter from './routes/bookings.js';
import feedbackRouter from './routes/feedback.js';
import faqRouter from './routes/faq.js';
import publicationsRouter from './routes/publications.js';
import chatRouter from './routes/chat.js';
import commentRouter from './routes/comment.js';

mongoose.set('bufferCommands', false);

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const clientDistPath = path.resolve(__dirname, '../client/dist');
const isProduction = process.env.NODE_ENV === 'production';

const app = express();

app.use(express.json());
app.use(cors({
  origin: [
    'https://brian-lupao-live.onrender.com',
    'http://localhost:5173',
    'http://localhost:5174',
  ],
  credentials: true,
  methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
  allowedHeaders: ['Content-Type', 'Authorization'],
}));

app.use(session({
  secret: process.env.SESSION_SECRET || process.env.JWT_SECRET || 'portfolio_dev_session_secret',
  resave: false,
  saveUninitialized: false,
}));

app.use(passport.initialize());
app.use(passport.session());

app.use('/api/auth', authRouter);
app.use('/api/blog', blogRouter);
app.use('/api/posts', postsRouter);
app.use('/api/site-settings', siteSettingsRouter);
app.use('/api/awards', awardRouter);
app.use('/api/award', awardRouter);
app.use('/api/experience', experienceRouter);
app.use('/api/projects', projectRouter);
app.use('/api/contact', contactRouter);
app.use('/api/bookings', bookingsRouter);
app.use('/api/feedback', feedbackRouter);
app.use('/api/faq', faqRouter);
app.use('/api/faqs', faqRouter);
app.use('/api/publications', publicationsRouter);
app.use('/api/chat', chatRouter);
app.use('/api/comment', commentRouter);

app.get('/api/health', (req, res) => {
  res.json({ message: 'Server is running' });
});

app.get('/', (req, res) => {
  res.json({ message: 'Server is running' });
});

const PORT = process.env.PORT || 5000;

app.listen(PORT, () => {
  console.log(`Server listening on port ${PORT}`);
});

const mongoUri = process.env.MONGO_URI || process.env.MONGODB_URI;
if (mongoUri && process.env.CONNECT_MONGO !== 'false') {
  mongoose
    .connect(mongoUri)
    .then(() => {
      console.log('MongoDB connected');
    })
    .catch((err) => {
      console.error('MongoDB connection error:', err.message);
      console.error('Continuing without database access. API routes that need MongoDB may return errors.');
    });
} else {
  console.warn('MongoDB connection skipped. Set CONNECT_MONGO=true with MONGO_URI to enable database access.');
}


