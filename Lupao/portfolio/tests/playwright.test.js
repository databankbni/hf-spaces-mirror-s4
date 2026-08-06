import { test, expect } from '@playwright/test';

const baseURL = process.env.E2E_BASE_URL || 'http://127.0.0.1:5176';

const pages = [
  { url: '/', name: 'Home', text: 'Brian Lupao' },
  { url: '/about', name: 'About', text: 'Researcher, Developer' },
  { url: '/projects', name: 'Projects', text: 'AU LecturePulse' },
  { url: '/blog', name: 'Blog', text: 'Writing' },
  { url: '/experience', name: 'Experience', text: 'MSc Researcher' },
  { url: '/now', name: 'Now', text: "What I'm doing now" },
  { url: '/contact', name: 'Contact', text: "Let's Talk" },
];

test.describe('Portfolio pages', () => {
  for (const item of pages) {
    test(`loads ${item.name}`, async ({ page }) => {
      await page.goto(`${baseURL}${item.url}`, { waitUntil: 'domcontentloaded' });
      await expect(page).toHaveURL(`${baseURL}${item.url}`);
      await expect(page.getByText(item.text).first()).toBeVisible();
    });
  }
});