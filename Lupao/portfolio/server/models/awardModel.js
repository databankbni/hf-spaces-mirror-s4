import mongoose from 'mongoose';

const awardSchema = new mongoose.Schema({
  icon: { type: String, default: 'Award' },
  title: { type: String, required: true },
  org: { type: String },
  description: { type: String },
  descriptionMarkdown: { type: String },
  imageUrl: { type: String },
  sourceLabel: { type: String },
  sourceUrl: { type: String },
  year: { type: Number },
  issuers: { type: [String], default: [] },
  order: { type: Number, default: 0 },
}, { timestamps: true });

export default mongoose.model('Award', awardSchema);