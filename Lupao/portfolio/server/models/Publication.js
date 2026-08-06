import mongoose from 'mongoose';

const publicationSchema = new mongoose.Schema({
  title: { type: String, required: true, trim: true },
  venue: { type: String, default: '' },
  year: { type: Number },
  type: { type: String, default: 'Publication' },
  status: { type: String, default: 'published' },
  doi: { type: String, default: '' },
  link: { type: String, default: '' },
  coAuthors: { type: [String], default: [] },
  order: { type: Number, default: 0 },
}, { timestamps: true });

export default mongoose.model('Publication', publicationSchema);
