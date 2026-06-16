import { createTheme, alpha } from '@mui/material/styles';

const ACCENT = '#00B4FF';
const ACCENT2 = '#7B2FBE';
const BG_BASE = '#080C14';
const BG_SURFACE = '#0D1526';
const BG_CARD = '#111D35';
const BG_ELEVATED = '#162040';

export const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: ACCENT, contrastText: '#080C14' },
    secondary: { main: ACCENT2 },
    success: { main: '#00D68F' },
    warning: { main: '#FFAA00' },
    error: { main: '#FF4D6D' },
    info: { main: '#4FC3F7' },
    background: { default: BG_BASE, paper: BG_CARD },
    text: {
      primary: '#E8F0FF',
      secondary: '#7A8BA8',
      disabled: '#4A5568',
    },
    divider: 'rgba(0, 180, 255, 0.1)',
  },
  typography: {
    fontFamily: "'Inter', -apple-system, sans-serif",
    h1: { fontWeight: 800, letterSpacing: '-0.02em' },
    h2: { fontWeight: 700, letterSpacing: '-0.015em' },
    h3: { fontWeight: 700, letterSpacing: '-0.01em' },
    h4: { fontWeight: 600 },
    h5: { fontWeight: 600 },
    h6: { fontWeight: 600 },
    subtitle1: { fontWeight: 500, color: '#7A8BA8' },
    button: { fontWeight: 600, textTransform: 'none', letterSpacing: '0.01em' },
    caption: { color: '#7A8BA8' },
    overline: { letterSpacing: '0.12em', fontWeight: 600, fontSize: '0.7rem' },
  },
  shape: { borderRadius: 10 },
  components: {
    MuiCssBaseline: {
      styleOverrides: { body: { scrollbarWidth: 'thin' } },
    },
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
          backgroundColor: BG_CARD,
          border: '1px solid rgba(0, 180, 255, 0.1)',
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
          backgroundColor: BG_CARD,
          border: '1px solid rgba(0, 180, 255, 0.1)',
          transition: 'border-color 0.2s, box-shadow 0.2s',
          '&:hover': {
            borderColor: 'rgba(0, 180, 255, 0.25)',
            boxShadow: '0 0 24px rgba(0, 180, 255, 0.12)',
          },
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: { borderRadius: 8, padding: '8px 20px', fontWeight: 600 },
        contained: {
          background: `linear-gradient(135deg, ${ACCENT} 0%, ${alpha(ACCENT, 0.8)} 100%)`,
          boxShadow: `0 4px 16px ${alpha(ACCENT, 0.3)}`,
          '&:hover': {
            boxShadow: `0 6px 24px ${alpha(ACCENT, 0.5)}`,
            transform: 'translateY(-1px)',
          },
        },
        outlined: {
          borderColor: 'rgba(0, 180, 255, 0.4)',
          '&:hover': { borderColor: ACCENT, backgroundColor: alpha(ACCENT, 0.06) },
        },
      },
    },
    MuiIconButton: {
      styleOverrides: {
        root: {
          '&:hover': { backgroundColor: alpha(ACCENT, 0.1) },
        },
      },
    },
    MuiTextField: {
      styleOverrides: {
        root: {
          '& .MuiOutlinedInput-root': {
            '& fieldset': { borderColor: 'rgba(0, 180, 255, 0.2)' },
            '&:hover fieldset': { borderColor: 'rgba(0, 180, 255, 0.4)' },
            '&.Mui-focused fieldset': { borderColor: ACCENT },
          },
        },
      },
    },
    MuiSelect: {
      styleOverrides: {
        root: {
          '& .MuiOutlinedInput-notchedOutline': { borderColor: 'rgba(0, 180, 255, 0.2)' },
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: { fontWeight: 600 },
      },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: {
          backgroundColor: BG_ELEVATED,
          border: '1px solid rgba(0, 180, 255, 0.2)',
          fontSize: '0.75rem',
        },
      },
    },
    MuiDrawer: {
      styleOverrides: {
        paper: { backgroundColor: BG_SURFACE, border: 'none' },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        head: { backgroundColor: BG_ELEVATED, fontWeight: 600, color: '#7A8BA8' },
        root: { borderColor: 'rgba(0, 180, 255, 0.08)' },
      },
    },
    MuiLinearProgress: {
      styleOverrides: {
        root: { borderRadius: 4, backgroundColor: 'rgba(0, 180, 255, 0.1)' },
        bar: { background: `linear-gradient(90deg, ${ACCENT} 0%, ${ACCENT2} 100%)` },
      },
    },
    MuiAlert: {
      styleOverrides: {
        root: { borderRadius: 10 },
      },
    },
    MuiTab: {
      styleOverrides: {
        root: { fontWeight: 600, textTransform: 'none' },
      },
    },
  },
});
