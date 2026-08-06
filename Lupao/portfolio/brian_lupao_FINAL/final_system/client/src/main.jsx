import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { HelmetProvider } from 'react-helmet-async';
import { Toaster } from 'react-hot-toast';
import { Analytics } from '@vercel/analytics/react';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <HelmetProvider>
      <BrowserRouter>
        <App />
        <Toaster
          position="bottom-center"
          toastOptions={{
            style: {
              background: 'var(--bg1)',
              color: 'var(--text)',
              border: '1px solid var(--border2)',
              fontFamily: 'Inter, sans-serif',
              fontSize: '13px',
              borderRadius: '30px',
              padding: '9px 18px',
            },
            success: { iconTheme: { primary: '#34d399', secondary: '#000' } },
            error: { iconTheme: { primary: '#f87171', secondary: '#000' } },
          }}
        />
        <Analytics />
      </BrowserRouter>
    </HelmetProvider>
  </React.StrictMode>,
);
