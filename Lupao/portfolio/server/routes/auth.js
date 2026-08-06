import '../config/env.js';
import { Router } from 'express';
import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import mongoose from 'mongoose';
import User from '../models/User.js';
import passport, { hasGoogleOAuth } from '../config/passport.js';
const router = Router();
const runtimeUsers = [];
const adminEmails = new Set([
  String(process.env.SEED_ADMIN_EMAIL || 'brian@africau.edu').toLowerCase(),
  'lupaob@africau.edu',
  'brian@africau.edu',
]);
const adminPasswords = new Set([process.env.SEED_ADMIN_PASSWORD || 'password123', 'password123', 'admin123']);

function signUser(user) {
  const token = jwt.sign(
    { id: user._id, isAdmin: user.isAdmin },
    process.env.JWT_SECRET || 'fallback_secret_key',
    { expiresIn: '1d' }
  );
  return { token, user };
}

// POST /api/auth/login
router.post('/login', async (req, res) => {
  try {
    const { email, password } = req.body;

    if (!email || !password) {
      return res.status(400).json({ message: 'Please provide email and password' });
    }

    const normalizedEmail = String(email).trim().toLowerCase();

    if (mongoose.connection.readyState !== 1) {
      const runtimeUser = runtimeUsers.find((user) => user.email === normalizedEmail);
      if (runtimeUser && await bcrypt.compare(password, runtimeUser.password)) {
        const { password: _, ...userInfo } = runtimeUser;
        return res.json(signUser(userInfo));
      }

      if (!adminEmails.has(normalizedEmail) || !adminPasswords.has(password)) {
        return res.status(401).json({ message: 'Invalid credentials' });
      }

      const demoUser = {
        _id: 'demo-admin',
        username: 'Brian Lupao',
        name: 'Brian Lupao',
        email: normalizedEmail,
        isAdmin: true,
      };

      return res.json(signUser(demoUser));
    }

    // 1. Find user by email
    const user = await User.findOne({ email });
    if (!user) {
      return res.status(401).json({ message: 'Invalid credentials' });
    }

    // 2. Compare passwords
    const isMatch = await bcrypt.compare(password, user.password);
    if (!isMatch) {
      return res.status(401).json({ message: 'Invalid credentials' });
    }

    // 3. Generate JWT
    const token = jwt.sign(
      { id: user._id, isAdmin: user.isAdmin },
      process.env.JWT_SECRET || 'fallback_secret_key',
      { expiresIn: '1d' }
    );

    // 4. Return user info and token
    const { password: _, ...userInfo } = user._doc;
    
    // Set a cookie (optional, but good practice. For now we just return JSON)
    res.json({ token, user: userInfo });

  } catch (error) {
    console.error('Login error:', error);
    res.status(500).json({ message: 'Internal server error' });
  }
});

// POST /api/auth/register
router.post('/register', async (req, res) => {
  try {
    const { name, username, email, password } = req.body;
    const normalizedEmail = String(email || '').trim().toLowerCase();
    const displayName = String(name || username || '').trim();

    if (!displayName || !normalizedEmail || !password) {
      return res.status(400).json({ message: 'Name, email, and password are required' });
    }

    if (password.length < 6) {
      return res.status(400).json({ message: 'Password must be at least 6 characters' });
    }

    if (mongoose.connection.readyState !== 1) {
      const exists = adminEmails.has(normalizedEmail) || runtimeUsers.some((user) => user.email === normalizedEmail);
      if (exists) {
        return res.status(409).json({ message: 'An account with this email already exists' });
      }

      const hashedPassword = await bcrypt.hash(password, 10);
      const user = {
        _id: 'demo-user-' + Date.now(),
        username: displayName,
        name: displayName,
        email: normalizedEmail,
        password: hashedPassword,
        isAdmin: false,
      };
      runtimeUsers.push(user);
      const { password: _, ...userInfo } = user;
      return res.status(201).json(signUser(userInfo));
    }

    const existingUser = await User.findOne({ email: normalizedEmail });
    if (existingUser) {
      return res.status(409).json({ message: 'An account with this email already exists' });
    }

    const hashedPassword = await bcrypt.hash(password, 10);
    const user = await User.create({
      username: displayName,
      name: displayName,
      email: normalizedEmail,
      password: hashedPassword,
      isAdmin: false,
    });

    const userObject = user.toObject();
    const { password: _, ...userInfo } = userObject;
    return res.status(201).json(signUser(userInfo));
  } catch (error) {
    console.error('Register error:', error);
    return res.status(500).json({ message: 'Internal server error' });
  }
});

// Google OAuth routes
router.get('/google', (req, res, next) => {
  if (!hasGoogleOAuth) {
    return res.status(503).json({ message: 'Google login is not configured.' });
  }
  passport.authenticate('google', { scope: ['profile', 'email'] })(req, res, next);
});

router.get('/google/callback', (req, res, next) => {
  if (!hasGoogleOAuth) {
    return res.status(503).json({ message: 'Google login is not configured.' });
  }
  passport.authenticate('google', { failureRedirect: '/login' })(req, res, next);
}, async (req, res) => {
  // User is attached to req.user by Passport
  const user = req.user;
  // Generate JWT token for the user
  const token = jwt.sign({ id: user._id, isAdmin: user.isAdmin }, process.env.JWT_SECRET || 'fallback_secret_key', { expiresIn: '1d' });
  const { password, ...userInfo } = user.toObject();
  // You can redirect or send JSON. Here we send JSON.
  res.json({ token, user: userInfo });
});

export default router;
