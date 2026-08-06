import { Router } from 'express';
import mongoose from 'mongoose';
import Booking from '../models/Booking.js';
import { verifyAdmin, verifyToken } from '../utils/verifyToken.js';

const router = Router();
const runtimeBookings = [];
const normalizeStatus = (value) => {
  const raw = String(value || '').trim().toLowerCase();
  if (['confirmed', 'approved', 'complete', 'completed'].includes(raw)) return 'approved';
  if (['cancelled', 'canceled', 'declined', 'rejected'].includes(raw)) return 'declined';
  return raw || 'pending';
};
const publicShape = (booking) => ({
  ...booking,
  studentName: booking.studentName || booking.name,
  fullName: booking.fullName || booking.name,
  preferredDate: booking.preferredDate || booking.date,
  appointmentType: booking.appointmentType || 'General Consultation',
});

router.get('/', verifyAdmin, async (req, res) => {
  try {
    const status = normalizeStatus(req.query.status || 'all');
    if (mongoose.connection.readyState !== 1) {
      const bookings = status === 'all' ? runtimeBookings : runtimeBookings.filter((item) => item.status === status);
      return res.json({ bookings: bookings.map(publicShape), success: true });
    }
    const query = status === 'all' ? {} : { status };
    const bookings = await Booking.find(query).sort({ createdAt: -1 });
    res.json({ bookings: bookings.map((item) => publicShape(item.toObject())), success: true });
  } catch (err) {
    res.status(500).json({ message: err.message || 'Failed to fetch bookings', success: false });
  }
});

router.get('/admin/bookings', verifyAdmin, async (req, res) => {
  req.url = '/';
  return router.handle(req, res);
});

router.get('/user/:userId', verifyToken, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    return res.json({ bookings: runtimeBookings.filter((item) => item.userId === req.params.userId || item.email === req.user.email).map(publicShape), success: true });
  }
  const bookings = await Booking.find({ userId: req.params.userId }).sort({ createdAt: -1 }).catch(() => []);
  res.json({ bookings: bookings.map((item) => publicShape(item.toObject())), success: true });
});

router.post('/', async (req, res) => {
  try {
    const name = String(req.body.name || req.body.fullName || req.body.studentName || '').trim();
    const email = String(req.body.email || '').trim().toLowerCase();
    const description = String(req.body.description || req.body.message || req.body.reason || '').trim();
    const date = req.body.date || req.body.preferredDate ? new Date(req.body.date || req.body.preferredDate) : new Date();
    if (!name || !email || !description) return res.status(400).json({ message: 'Name, email, and description are required', success: false });
    if (mongoose.connection.readyState !== 1) {
      const booking = { _id: 'booking-' + Date.now(), userId: req.body.userId || '', name, email, description, date: date.toISOString(), status: 'pending', createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() };
      runtimeBookings.unshift(booking);
      return res.status(201).json({ booking: publicShape(booking), message: 'Booking received in local mode', success: true });
    }
    const booking = await Booking.create({ name, email, description, date, userId: req.body.userId });
    res.status(201).json({ booking: publicShape(booking.toObject()), message: 'Booking received', success: true });
  } catch (err) {
    res.status(400).json({ message: err.message || 'Failed to create booking', success: false });
  }
});

async function updateStatus(req, res) {
  try {
    const status = normalizeStatus(req.body.status);
    if (!['pending', 'approved', 'declined'].includes(status)) return res.status(400).json({ message: 'Invalid booking status', success: false });
    if (mongoose.connection.readyState !== 1) {
      const booking = runtimeBookings.find((item) => item._id === req.params.id);
      if (!booking) return res.status(404).json({ message: 'Booking not found', success: false });
      booking.status = status;
      booking.updatedAt = new Date().toISOString();
      return res.json({ booking: publicShape(booking), success: true });
    }
    const booking = await Booking.findByIdAndUpdate(req.params.id, { status }, { new: true });
    if (!booking) return res.status(404).json({ message: 'Booking not found', success: false });
    res.json({ booking: publicShape(booking.toObject()), success: true });
  } catch (err) {
    res.status(400).json({ message: err.message || 'Failed to update booking', success: false });
  }
}

router.patch('/:id/status', verifyAdmin, updateStatus);
router.put('/:id/status', verifyAdmin, updateStatus);

router.delete('/:id', verifyAdmin, async (req, res) => {
  try {
    if (mongoose.connection.readyState !== 1) {
      const index = runtimeBookings.findIndex((item) => item._id === req.params.id);
      if (index === -1) return res.status(404).json({ message: 'Booking not found', success: false });
      runtimeBookings.splice(index, 1);
      return res.json({ message: 'Booking deleted', success: true });
    }
    const booking = await Booking.findByIdAndDelete(req.params.id);
    if (!booking) return res.status(404).json({ message: 'Booking not found', success: false });
    res.json({ message: 'Booking deleted', success: true });
  } catch (err) {
    res.status(500).json({ message: err.message || 'Failed to delete booking', success: false });
  }
});

export default router;
