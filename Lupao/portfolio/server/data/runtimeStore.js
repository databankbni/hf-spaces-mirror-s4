import { fallbackPosts, fallbackProjects, fallbackSettings } from './fallbackPortfolioData.js';

const clone = (value) => JSON.parse(JSON.stringify(value));
const nowIso = () => new Date().toISOString();
const slugify = (value) => String(value || '')
  .trim()
  .toLowerCase()
  .replace(/[^a-z0-9]+/g, '-')
  .replace(/^-+|-+$/g, '') || 'untitled';

export const runtimePosts = clone(fallbackPosts).map((post, index) => ({
  ...post,
  _id: post._id || `post-${index + 1}`,
  updatedAt: post.updatedAt || post.createdAt || post.publishedAt || nowIso(),
  createdAt: post.createdAt || post.publishedAt || nowIso(),
}));

export const runtimeProjects = clone(fallbackProjects).map((project, index) => ({
  ...project,
  _id: project._id || `project-${index + 1}`,
  updatedAt: project.updatedAt || nowIso(),
  createdAt: project.createdAt || nowIso(),
}));

export const runtimeExperiences = clone(fallbackSettings.experience || []).map((experience, index) => ({
  ...experience,
  _id: experience._id || `experience-${index + 1}`,
  updatedAt: experience.updatedAt || nowIso(),
  createdAt: experience.createdAt || nowIso(),
}));

export function makePost(input = {}, existing = {}) {
  const title = String(input.title || existing.title || 'Untitled post').trim();
  const slug = slugify(input.slug || existing.slug || title);
  const content = String(input.content || existing.content || input.excerpt || existing.excerpt || '');
  const words = content.trim() ? content.trim().split(/\s+/).length : 0;
  const updatedAt = nowIso();

  return {
    ...existing,
    ...input,
    title,
    slug,
    content,
    excerpt: input.excerpt ?? existing.excerpt ?? input.summary ?? existing.summary ?? '',
    summary: input.summary ?? input.excerpt ?? existing.summary ?? existing.excerpt ?? '',
    category: input.category || existing.category || 'Opinion',
    status: input.status || existing.status || 'draft',
    tags: Array.isArray(input.tags) ? input.tags : existing.tags || [],
    readTime: Number(input.readTime || existing.readTime || Math.max(1, Math.ceil(words / 220))),
    featured: Boolean(input.featured ?? existing.featured ?? false),
    views: Number(input.views ?? existing.views ?? 0),
    likes: Number(input.likes ?? existing.likes ?? 0),
    publishedAt: input.publishedAt || existing.publishedAt || (input.status === 'published' ? updatedAt : undefined),
    updatedAt,
    createdAt: existing.createdAt || updatedAt,
  };
}

export function makeProject(input = {}, existing = {}) {
  const title = String(input.title || existing.title || 'Untitled project').trim();
  return {
    ...existing,
    ...input,
    title,
    slug: slugify(input.slug || existing.slug || title),
    label: input.label || existing.label || 'Dashboard project',
    description: input.description || existing.description || '',
    tags: Array.isArray(input.tags) ? input.tags : existing.tags || [],
    status: input.status || existing.status || 'active',
    updatedAt: nowIso(),
    createdAt: existing.createdAt || nowIso(),
  };
}

export function makeExperience(input = {}, existing = {}) {
  const title = String(input.title || existing.title || 'Untitled experience').trim();
  return {
    ...existing,
    ...input,
    title,
    company: input.company || existing.company || '',
    dateRange: input.dateRange || existing.dateRange || '',
    description: input.description || existing.description || '',
    tags: Array.isArray(input.tags) ? input.tags : existing.tags || [],
    order: Number(input.order ?? existing.order ?? 0),
    currentlyWorking: Boolean(input.currentlyWorking ?? existing.currentlyWorking ?? false),
    updatedAt: nowIso(),
    createdAt: existing.createdAt || nowIso(),
  };
}
