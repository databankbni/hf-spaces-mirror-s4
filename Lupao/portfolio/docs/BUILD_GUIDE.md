# Deployment Guide: Production Build

## 1. Local Production Build
Before deploying, verify your production build:
```bash
npm run build
```

This generates the `dist/` folder containing optimized, static assets.

## 2. Deployment Options

### A. Vercel (Recommended)

1. Install the Vercel CLI: `npm i -g vercel`
2. Run `vercel` in your project root.
3. Follow the prompts (usually defaults are correct for Vite projects).
4. Your site will be live instantly.

### B. Netlify

1. Connect your GitHub repository to Netlify.
2. Set "Build Command" to `npm run build` and "Publish Directory" to `dist`.
3. Click "Deploy Site."

## 3. Post-Deployment Checklist

* [ ] Configure custom domain (e.g., `www.yourname.dev`) via your hosting provider.
* [ ] Set up site analytics to monitor traffic.
* [ ] Periodically check the `docs/completion_certificate.md` baseline against new audits.
