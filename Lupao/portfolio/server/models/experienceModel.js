import mongoose from 'mongoose';

const experienceSchema = new mongoose.Schema({
  title: { type: String, required: true },
  company: { type: String },
  dateRange: { type: String },
  description: { type: String },
  descriptionMarkdown: { type: String },
  imageUrl: { type: String },
  sourceLabel: { type: String },
  sourceUrl: { type: String },
  startDate: { type: Date },
  endDate: { type: Date },
  currentlyWorking: { type: Boolean, default: false },
  tags: { type: [String], default: [] },
  order: { type: Number, default: 0 },
}, { timestamps: true });

export default mongoose.model('Experience', experienceSchema);