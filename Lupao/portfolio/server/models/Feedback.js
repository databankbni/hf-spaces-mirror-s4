import mongoose from 'mongoose';

const feedbackSchema = new mongoose.Schema({
  subject: { type: String, required: true, trim: true, maxlength: 160 },
  message: { type: String, trim: true, default: '', maxlength: 2000 },
  type: { type: String, enum: ['General feedback', 'Technical issue', 'Collaboration request', 'Welfare / support'], default: 'General feedback' },
  status: { type: String, enum: ['open', 'in progress', 'resolved'], default: 'open', index: true },
  submittedBy: { type: mongoose.Schema.Types.ObjectId, ref: 'User', default: null },
}, { timestamps: true });

export default mongoose.model('FeedbackItem', feedbackSchema);
