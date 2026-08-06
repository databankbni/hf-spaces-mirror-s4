import path from 'path';
import { fileURLToPath } from 'url';
import dotenv from 'dotenv';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const serverDir = path.resolve(__dirname, '..');
const rootDir = path.resolve(serverDir, '..');
const isProduction = process.env.NODE_ENV === 'production';

const envFiles = isProduction
  ? [
      path.join(rootDir, '.env.production'),
      path.join(serverDir, '.env.production'),
      path.join(serverDir, '.env.local'),
      path.join(rootDir, '.env.local'),
      path.join(serverDir, '.env'),
      path.join(rootDir, '.env'),
    ]
  : [
      path.join(serverDir, '.env.local'),
      path.join(rootDir, '.env.local'),
      path.join(serverDir, '.env'),
      path.join(rootDir, '.env'),
    ];

for (const envPath of envFiles) {
  dotenv.config({ path: envPath, override: false });
}

process.env.MONGO_URI = process.env.MONGO_URI || process.env.MONGODB_URI || '';
process.env.MONGODB_URI = process.env.MONGODB_URI || process.env.MONGO_URI || '';
process.env.JWT_SECRET = process.env.JWT_SECRET || process.env.TOKEN_SECRET || 'fallback_secret_key';
process.env.TOKEN_SECRET = process.env.TOKEN_SECRET || process.env.JWT_SECRET;
process.env.SESSION_SECRET = process.env.SESSION_SECRET || process.env.JWT_SECRET || 'portfolio_dev_session_secret';
process.env.FRONTEND_URL = process.env.FRONTEND_URL || process.env.CLIENT_URL || 'http://localhost:5176';
process.env.CLIENT_URL = process.env.CLIENT_URL || process.env.FRONTEND_URL;

export const mongoUri = process.env.MONGO_URI || process.env.MONGODB_URI || '';
export const jwtSecret = process.env.JWT_SECRET;
