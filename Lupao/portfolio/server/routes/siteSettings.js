import { Router } from 'express';
import mongoose from 'mongoose';
import { fallbackSettings } from '../data/fallbackPortfolioData.js';
import { verifyAdmin } from '../utils/verifyToken.js';

const router = Router();
const clone = (value) => JSON.parse(JSON.stringify(value));
let runtimeSettings = clone(fallbackSettings);

function mergeSettings(base, patch) {
  const next = { ...base, ...patch };
  next.stats = { ...(base.stats || {}), ...(patch.stats || {}) };
  next.about = { ...(base.about || {}), ...(patch.about || {}) };
  next.now = { ...(base.now || {}), ...(patch.now || {}) };
  next.social = { ...(base.social || {}), ...(patch.social || {}) };
  next.contact = { ...(base.contact || {}), ...(patch.contact || {}) };
  return next;
}

router.get('/', async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    return res.json({ settings: runtimeSettings });
  }

  try {
    const { default: SiteSettings } = await import('../models/siteSettingsModel.js');
    const settings = await SiteSettings.getSingleton();
    res.json({ settings });
  } catch (err) {
    console.error('Site settings fallback:', err.message);
    res.json({ settings: runtimeSettings });
  }
});

router.put('/', verifyAdmin, async (req, res) => {
  const patch = req.body?.settings || req.body || {};
  if (mongoose.connection.readyState !== 1) {
    runtimeSettings = mergeSettings(runtimeSettings, patch);
    return res.json({ settings: runtimeSettings, message: 'Site settings updated in runtime mode' });
  }

  const { default: SiteSettings } = await import('../models/siteSettingsModel.js');
  const current = await SiteSettings.getSingleton();
  const update = mergeSettings(current.toObject(), patch);
  Object.assign(current, update);
  await current.save();
  res.json({ settings: current, message: 'Site settings updated' });
});

router.patch('/', verifyAdmin, async (req, res) => {
  req.method = 'PUT';
  return router.handle(req, res);
});

export default router;
