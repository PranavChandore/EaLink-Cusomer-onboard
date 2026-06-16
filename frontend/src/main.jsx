import React from 'react';
import ReactDOM from 'react-dom/client';
import { ThemeProvider } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';
import { Toaster } from 'react-hot-toast';
import App from './App';
import { theme } from './theme';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <App />
      <Toaster
        position="top-right"
        toastOptions={{
          style: {
            background: '#162040',
            color: '#E8F0FF',
            border: '1px solid rgba(0, 180, 255, 0.2)',
            fontFamily: "'Inter', sans-serif",
            fontSize: '13px',
          },
          success: { iconTheme: { primary: '#00D68F', secondary: '#162040' } },
          error: { iconTheme: { primary: '#FF4D6D', secondary: '#162040' } },
        }}
      />
    </ThemeProvider>
  </React.StrictMode>
);
