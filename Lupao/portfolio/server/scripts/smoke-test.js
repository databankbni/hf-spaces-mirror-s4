import { fallbackSettings, fallbackPosts, fallbackProjects } from '../data/fallbackPortfolioData.js';

const checks = [
  ['hero slides', fallbackSettings.heroSlides?.length >= 1],
  ['projects', fallbackProjects.length >= 1],
  ['posts', fallbackPosts.length >= 1],
  ['experience', fallbackSettings.experience?.length >= 1],
];

const failed = checks.filter(([, ok]) => !ok);
if (failed.length) {
  console.error(`Smoke test failed: ${failed.map(([name]) => name).join(', ')}`);
  process.exit(1);
}

console.log('Server smoke test passed.');