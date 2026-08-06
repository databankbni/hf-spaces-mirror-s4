import mongoose from 'mongoose';

const bookingSchema = new mongoose.Schema({
  name: { type: String, required: true, trim: true, maxlength: 100 },
  email: { type: String, required: true, trim: true, lowercase: true },
  description: { type: String, required: true, trim: true, maxlength: 1000 },
  date: { type: Date, default: Date.now },
  status: { type: String, enum: ['pending', 'approved', 'declined'], default: 'pending', index: true },
}, { timestamps: true });

export default mongoose.model('Booking', bookingSchema);
