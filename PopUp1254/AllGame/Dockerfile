FROM node:20-slim
WORKDIR /app
ENV NODE_ENV=production

# ── Portal (root) ─────────────────────────────────────────────
COPY package.json ./
RUN npm install --omit=dev

# ── TowerAttackRemaster (mounted at /tower) ──────────────────
COPY TowerAttackRemaster/package.json TowerAttackRemaster/package-lock.json ./TowerAttackRemaster/
RUN npm ci --omit=dev --prefix TowerAttackRemaster

# ── MarketShop (mounted at /market) ──────────────────────────
COPY MarketShop/package.json ./MarketShop/package.json
RUN npm install --omit=dev --prefix MarketShop

# ── Copy the rest of the source (portal + both games) ────────
COPY . .

EXPOSE 7860
CMD ["node", "server.js"]
