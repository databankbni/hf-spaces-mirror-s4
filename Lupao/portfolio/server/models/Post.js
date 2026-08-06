import mongoose from 'mongoose';

const blockChildSchema = new mongoose.Schema({ text: { type: String, default: '' } }, { _id: false });
const bodyBlockSchema = new mongoose.Schema({
  type: { type: String, default: 'paragraph' },
  level: { type: Number },
  children: { type: [blockChildSchema], default: [] },
}, { _id: false });

const postSchema = new mongoose.Schema({
  title: { type: String, required: true },
  slug: { type: String, required: true, unique: true },
  excerpt: { type: String },
  summary: { type: String },
  content: { type: String },
  body: { type: [bodyBlockSchema], default: [] },
  category: { type: String, default: 'Opinion' },
  tags: { type: [String], default: [] },
  status: { type: String, enum: ['published', 'draft'], default: 'draft' },
  readTime: { type: Number, default: 5 },
  wordCount: { type: Number },
  featured: { type: Boolean, default: false },
  views: { type: Number, default: 0 },
  likes: { type: Number, default: 0 },
  coverImage: { type: String, default: '' },
  publishedAt: { type: Date },
  author: { type: mongoose.Schema.Types.ObjectId, ref: 'User' },
}, { timestamps: true });

export default mongoose.model('Post', postSchema);