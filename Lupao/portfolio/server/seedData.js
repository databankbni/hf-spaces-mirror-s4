import mongoose from 'mongoose';
import dotenv from 'dotenv';
import bcrypt from 'bcryptjs';

import User from './models/User.js';
import Post from './models/Post.js';
import Project from './models/projectModel.js';
import Award from './models/awardModel.js';
import Experience from './models/experienceModel.js';
import SiteSettings from './models/siteSettingsModel.js';
import { fallbackSettings, fallbackPosts, fallbackProjects } from './data/fallbackPortfolioData.js';

dotenv.config({ path: '.env.local' });

const MONGO_URI = process.env.MONGO_URI;

if (!MONGO_URI) {
  console.error('MONGO_URI is not set. Add it to server/.env.local before seeding MongoDB.');
  process.exit(1);
}

async function upsertAdmin() {
  const password = await bcrypt.hash(process.env.SEED_ADMIN_PASSWORD || 'password123', 10);
  const user = await User.findOneAndUpdate(
    { email: process.env.SEED_ADMIN_EMAIL || 'brian@africau.edu' },
    {
      username: 'brianlupao',
      email: process.env.SEED_ADMIN_EMAIL || 'brian@africau.edu',
      password,
      isAdmin: true,
    },
    { upsert: true, new: true, setDefaultsOnInsert: true }
  );
  console.log(`Admin ready: ${user.email}`);
  return user;
}

async function seedSettings() {
  await SiteSettings.findOneAndUpdate(
    { singletonKey: 'main' },
    { ...fallbackSettings, singletonKey: 'main' },
    { upsert: true, new: true, setDefaultsOnInsert: true }
  );
  console.log(`Site settings seeded: ${fallbackSettings.heroSlides.length} hero slides`);
}

async function seedPosts(authorId) {
  for (const post of fallbackPosts) {
    await Post.findOneAndUpdate(
      { slug: post.slug },
      { ...post, author: authorId },
      { upsert: true, new: true, setDefaultsOnInsert: true }
    );
  }
  console.log(`Posts seeded: ${fallbackPosts.length}`);
}

async function seedProjects() {
  for (const project of fallbackProjects) {
    await Project.findOneAndUpdate(
      { slug: project.slug },
      project,
      { upsert: true, new: true, setDefaultsOnInsert: true }
    );
  }
  console.log(`Projects seeded: ${fallbackProjects.length}`);
}

async function seedExperienceAndAwards() {
  for (const item of fallbackSettings.experience || []) {
    await Experience.findOneAndUpdate(
      { title: item.title, company: item.company },
      item,
      { upsert: true, new: true, setDefaultsOnInsert: true }
    );
  }

  for (const award of fallbackSettings.awards || []) {
    await Award.findOneAndUpdate(
      { title: award.title, year: award.year },
      { ...award, issuers: award.org ? [award.org] : [] },
      { upsert: true, new: true, setDefaultsOnInsert: true }
    );
  }

  console.log(`Experience seeded: ${(fallbackSettings.experience || []).length}`);
  console.log(`Awards seeded: ${(fallbackSettings.awards || []).length}`);
}

async function main() {
  try {
    await mongoose.connect(MONGO_URI, { serverSelectionTimeoutMS: 10000 });
    console.log('Connected to MongoDB');

    const admin = await upsertAdmin();
    await seedSettings();
    await seedPosts(admin._id);
    await seedProjects();
    await seedExperienceAndAwards();

    console.log('Full seed complete.');
    await mongoose.disconnect();
  } catch (err) {
    console.error('Seed failed:', err.message);
    process.exit(1);
  }
}

main();