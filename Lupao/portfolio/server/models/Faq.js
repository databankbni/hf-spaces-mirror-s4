import mongoose from 'mongoose';

const faqSchema = new mongoose.Schema({
  question: { type: String, required: true, trim: true, maxlength: 240 },
  answer: { type: String, required: true, trim: true, maxlength: 1400 },
  category: { type: String, default: 'General' },
  order: { type: Number, default: 0 },
}, { timestamps: true });

export default mongoose.model('FaqItem', faqSchema);
