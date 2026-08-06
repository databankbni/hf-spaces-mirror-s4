import { test, expect } from '@playwright/test';

const BASE_URL = process.env.BASE_URL || 'http://127.0.0.1:5176';

const pages = [
  { url: '/', heading: 'I build things', content: 'AU LecturePulse' },
  { url: '/about', heading: 'Researcher, Developer', content: 'Africa University' },
  { url: '/projects', heading: 'Projects', content: 'SSFWS' },
  { url: '/blog', heading: 'Writing', content: 'Digital Governance Gap' },
  { url: '/experience', heading: 'Experience', content: 'MSc Researcher' },
  { url: '/now', heading: "What I'm doing now", content: 'AU LecturePulse' },
  { url: '/contact', heading: "Let's Talk", content: 'Get in touch' },
];

test.describe('Finished portfolio public experience', () => {
  for (const item of pages) {
    test(`renders ${item.url}`, async ({ page }) => {
      await page.goto(`${BASE_URL}${item.url}`, { waitUntil: 'domcontentloaded' });
      await expect(page.locator('nav')).toBeVisible();
      await expect(page.getByText(item.heading).first()).toBeVisible();
      await expect(page.getByText(item.content).first()).toBeVisible();
      await expect(page.locator('body')).toHaveCSS('background-color', /rgb/);
    });
  }
});