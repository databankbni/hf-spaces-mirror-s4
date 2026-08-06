import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  // Adjust the base path if the app is served from a sub‑path
  // base: '/client/',
  // You can customize the development server port if needed
  // server: { port: 3000 },
});