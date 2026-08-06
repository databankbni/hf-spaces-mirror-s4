import mongoose from 'mongoose';

const heroSlideSchema = new mongoose.Schema({
  tag: { type: String, default: '' },
  titleLines: { type: [String], default: [] },
  accentWord: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  ctaLabel: { type: String, default: '' },
  ctaLink: { type: String, default: '' },
  secondaryCtaLabel: { type: String, default: '' },
  secondaryCtaLink: { type: String, default: '' },
  theme: { type: String, enum: ['amber', 'indigo', 'green', 'violet'], default: 'amber' },
}, { _id: false });

const statsSchema = new mongoose.Schema({
  papers: { type: Number, default: 0 },
  projects: { type: Number, default: 0 },
  articles: { type: Number, default: 0 },
  years: { type: Number, default: 0 },
}, { _id: false });

const nowItemSchema = new mongoose.Schema({
  icon: { type: String, default: 'Pin' },
  title: { type: String, default: '' },
  description: { type: String, default: '' },
  badge: { type: String, default: '' },
  badgeType: { type: String, enum: ['green', 'amber', 'blue', 'rose'], default: 'green' },
}, { _id: false });

const leadershipSchema = new mongoose.Schema({
  title: { type: String, default: '' },
  organization: { type: String, default: '' },
  period: { type: String, default: '' },
  description: { type: String, default: '' },
  sourceLabel: { type: String, default: '' },
  sourceUrl: { type: String, default: '' },
  tags: { type: [String], default: [] },
}, { _id: true });

const educationSchema = new mongoose.Schema({
  degree: { type: String, default: '' },
  school: { type: String, default: '' },
  years: { type: String, default: '' },
}, { _id: false });

const experienceSchema = new mongoose.Schema({
  dateRange: { type: String, default: '' },
  title: { type: String, default: '' },
  company: { type: String, default: '' },
  description: { type: String, default: '' },
  tags: { type: [String], default: [] },
  order: { type: Number, default: 0 },
}, { _id: false });

const publicationSchema = new mongoose.Schema({
  title: { type: String, default: '' },
  venue: { type: String, default: '' },
  year: { type: Number, default: new Date().getFullYear() },
  type: { type: String, default: 'Conference Paper' },
  status: { type: String, default: 'Published' },
  doi: { type: String, default: '' },
  link: { type: String, default: '' },
  coAuthors: { type: [String], default: [] },
  order: { type: Number, default: 0 },
}, { _id: true });

const awardSchema = new mongoose.Schema({
  icon: { type: String, default: 'Award' },
  title: { type: String, default: '' },
  org: { type: String, default: '' },
  year: { type: Number, default: new Date().getFullYear() },
  description: { type: String, default: '' },
  order: { type: Number, default: 0 },
}, { _id: true });

const siteSettingsSchema = new mongoose.Schema({
  singletonKey: { type: String, default: 'main', unique: true },
  heroSlides: { type: [heroSlideSchema], default: [] },
  stats: { type: statsSchema, default: () => ({}) },
  now: {
    updatedLabel: { type: String, default: '' },
    building: { type: [nowItemSchema], default: [] },
    reading: { type: [nowItemSchema], default: [] },
    learning: { type: [nowItemSchema], default: [] },
    listening: { type: [nowItemSchema], default: [] },
    watching: { type: [nowItemSchema], default: [] },
    life: { type: [nowItemSchema], default: [] },
  },
  about: {
    bio: { type: [String], default: [] },
    researchInterests: { type: String, default: '' },
    education: { type: [educationSchema], default: [] },
    leadership: { type: [leadershipSchema], default: [] },
    location: { type: String, default: '' },
    institution: { type: String, default: '' },
    email: { type: String, default: '' },
  },
  experience: { type: [experienceSchema], default: [] },
  publications: { type: [publicationSchema], default: [] },
  awards: { type: [awardSchema], default: [] },
  social: {
    linkedin: { type: String, default: '' },
    github: { type: String, default: '' },
    scholar: { type: String, default: '' },
    cvUrl: { type: String, default: '' },
  },
  contact: {
    email: { type: String, default: '' },
    institution: { type: String, default: '' },
    linkedin: { type: String, default: '' },
    responseTime: { type: String, default: 'Usually within 48 hours' },
    collaborationNote: { type: String, default: '' },
  },
  profile: { type: mongoose.Schema.Types.Mixed, default: {} },
  techStack: { type: [String], default: [] },
  skills: { type: [mongoose.Schema.Types.Mixed], default: [] },
  interests: { type: [String], default: [] },
}, { timestamps: true });

siteSettingsSchema.statics.getSingleton = async function getSingleton() {
  let doc = await this.findOne({ singletonKey: 'main' });
  if (!doc) doc = await this.create({ singletonKey: 'main' });
  return doc;
};

export default mongoose.model('SiteSettings', siteSettingsSchema);