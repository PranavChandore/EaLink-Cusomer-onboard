import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, TextField, Button, Typography,
  InputAdornment, IconButton, Alert, CircularProgress,
} from '@mui/material';
import { Visibility, VisibilityOff, Bolt } from '@mui/icons-material';
import { authApi } from '../services/api';
import { useAuthStore } from '../store';
import toast from 'react-hot-toast';

export default function LoginPage() {
  const navigate = useNavigate();
  const { login } = useAuthStore();
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('');
  const [showPass, setShowPass] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await authApi.login(username, password);
      login(res.data.access_token);
      toast.success('Welcome to EarthLink Automation Platform!');
      navigate('/dashboard');
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed. Check credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box sx={{
      minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'radial-gradient(ellipse at 50% 0%, rgba(0,180,255,0.08) 0%, transparent 60%), #080C14',
      p: 2,
    }}>
      {/* Background grid lines */}
      <Box sx={{
        position: 'fixed', inset: 0, zIndex: 0,
        backgroundImage: 'linear-gradient(rgba(0,180,255,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(0,180,255,0.03) 1px, transparent 1px)',
        backgroundSize: '40px 40px',
      }} />

      <Box sx={{ position: 'relative', zIndex: 1, width: '100%', maxWidth: 420 }}>
        {/* Logo */}
        <Box sx={{ textAlign: 'center', mb: 4 }}>
          <Box sx={{
            width: 64, height: 64, borderRadius: '18px', mx: 'auto', mb: 2,
            background: 'linear-gradient(135deg, #00B4FF 0%, #7B2FBE 100%)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            boxShadow: '0 0 32px rgba(0,180,255,0.4), 0 0 64px rgba(0,180,255,0.15)',
            animation: 'pulse-glow 3s ease-in-out infinite',
          }}>
            <Bolt sx={{ fontSize: 32, color: '#fff' }} />
          </Box>
          <Typography variant="h4" fontWeight={800} sx={{
            background: 'linear-gradient(135deg, #00B4FF, #7B2FBE)',
            WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
          }}>
            EarthLink
          </Typography>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.85rem', mt: 0.5 }}>
            Automation Platform
          </Typography>
        </Box>

        <Card sx={{ borderRadius: '16px', border: '1px solid rgba(0,180,255,0.15)', bgcolor: '#0D1526' }}>
          <CardContent sx={{ p: 4 }}>
            <Typography variant="h6" fontWeight={700} mb={0.5}>Welcome back</Typography>
            <Typography sx={{ color: '#7A8BA8', fontSize: '0.85rem', mb: 3 }}>
              Sign in to access the platform
            </Typography>

            {error && <Alert severity="error" sx={{ mb: 2, borderRadius: '8px' }}>{error}</Alert>}

            <form onSubmit={handleLogin}>
              <TextField
                fullWidth label="Username" value={username}
                onChange={(e) => setUsername(e.target.value)}
                sx={{ mb: 2 }} size="small"
              />
              <TextField
                fullWidth label="Password" type={showPass ? 'text' : 'password'}
                value={password} onChange={(e) => setPassword(e.target.value)}
                sx={{ mb: 3 }} size="small"
                InputProps={{
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton size="small" onClick={() => setShowPass(!showPass)}>
                        {showPass ? <VisibilityOff fontSize="small" /> : <Visibility fontSize="small" />}
                      </IconButton>
                    </InputAdornment>
                  ),
                }}
              />
              <Button
                type="submit" fullWidth variant="contained" size="large"
                disabled={loading}
                sx={{ borderRadius: '10px', py: 1.2, fontSize: '0.95rem' }}
              >
                {loading ? <CircularProgress size={20} sx={{ color: '#fff' }} /> : 'Sign In'}
              </Button>
            </form>

            <Box sx={{ mt: 2, p: 1.5, bgcolor: 'rgba(0,180,255,0.05)', borderRadius: '8px', border: '1px solid rgba(0,180,255,0.1)' }}>
              <Typography sx={{ fontSize: '0.72rem', color: '#4A5568', textAlign: 'center' }}>
                Default: admin / earthlink123
              </Typography>
            </Box>
          </CardContent>
        </Card>
      </Box>
    </Box>
  );
}
