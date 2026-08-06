import mongoose from 'mongoose';

const projectSchema = new mongoose.Schema({
  title: { type: String, required: true },
  slug: { type: String, required: true, unique: true },
  label: { type: String, default: 'Project' },
  icon: { type: String, default: 'BL' },
  description: { type: String },
  descriptionMarkdown: { type: String },
  imageUrl: { type: String },
  techStack: { type: [String], default: [] },
  tags: { type: [String], default: [] },
  githubLink: { type: String },
  liveDemo: { type: String },
  link: { type: String, default: '/projects' },
  repo: { type: String, default: '' },
  featured: { type: Boolean, default: false },
  status: { type: String, enum: ['published', 'draft', 'active', 'completed'], default: 'published' },
  order: { type: Number, default: 0 },
}, { timestamps: true });

export default mongoose.model('Project', projectSchema);