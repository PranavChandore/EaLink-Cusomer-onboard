import { useState } from 'react';
import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import {
  Box, Drawer, List, ListItem, ListItemButton, ListItemIcon,
  ListItemText, Typography, Divider, Tooltip, IconButton, Chip, Avatar,
} from '@mui/material';
import {
  Dashboard, AccountTree, People, Assessment, SmartToy,
  Settings, Menu, MenuOpen, Bolt, PowerSettingsNew, Circle, Storage,
} from '@mui/icons-material';
import { useAuthStore, useUIStore } from '../../store';

const DRAWER_WIDTH = 240;
const DRAWER_MINI = 64;

const NAV_ITEMS = [
  { path: '/dashboard', label: 'Dashboard', icon: <Dashboard /> },
  { path: '/workflow', label: 'Workflow Builder', icon: <AccountTree /> },
  { path: '/customers', label: 'Customer Inventory', icon: <People /> },
  { path: '/reports', label: 'Reports', icon: <Assessment /> },
  { path: '/data-explorer', label: 'Data Explorer', icon: <Storage />, badge: 'NEW' },
  { path: '/ai', label: 'AI Command', icon: <SmartToy />, badge: 'AI' },
];

const ENV_COLORS = { DEV: '#4FC3F7', QAS: '#00D68F', PROD: '#FF4D6D' };

export default function Layout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { logout } = useAuthStore();
  const { sidebarOpen, toggleSidebar } = useUIStore();
  const [hoveredEnv] = useState('QAS');

  const drawerWidth = sidebarOpen ? DRAWER_WIDTH : DRAWER_MINI;

  return (
    <Box sx={{ display: 'flex', height: '100vh', bgcolor: 'background.default' }}>
      {/* Sidebar */}
      <Drawer
        variant="permanent"
        sx={{
          width: drawerWidth,
          flexShrink: 0,
          transition: 'width 0.25s cubic-bezier(0.4,0,0.2,1)',
          '& .MuiDrawer-paper': {
            width: drawerWidth,
            overflowX: 'hidden',
            transition: 'width 0.25s cubic-bezier(0.4,0,0.2,1)',
            bgcolor: '#080C14',
            borderRight: '1px solid rgba(0,180,255,0.1)',
            display: 'flex',
            flexDirection: 'column',
          },
        }}
      >
        {/* Logo */}
        <Box sx={{ p: 2, display: 'flex', alignItems: 'center', gap: 1.5, minHeight: 64 }}>
          <Box sx={{
            width: 36, height: 36, borderRadius: '10px',
            background: 'linear-gradient(135deg, #00B4FF 0%, #7B2FBE 100%)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            flexShrink: 0,
            boxShadow: '0 0 16px rgba(0,180,255,0.4)',
          }}>
            <Bolt sx={{ fontSize: 20, color: '#fff' }} />
          </Box>
          {sidebarOpen && (
            <Box>
              <Typography variant="subtitle2" sx={{ fontWeight: 800, color: '#E8F0FF', lineHeight: 1.1 }}>
                EarthLink
              </Typography>
              <Typography sx={{ fontSize: '0.65rem', color: '#00B4FF', letterSpacing: '0.1em', textTransform: 'uppercase', fontWeight: 600 }}>
                Auto Platform
              </Typography>
            </Box>
          )}
          <Box sx={{ ml: 'auto' }}>
            <Tooltip title={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'} placement="right">
              <IconButton size="small" onClick={toggleSidebar} sx={{ color: '#7A8BA8' }}>
                {sidebarOpen ? <MenuOpen fontSize="small" /> : <Menu fontSize="small" />}
              </IconButton>
            </Tooltip>
          </Box>
        </Box>

        <Divider sx={{ borderColor: 'rgba(0,180,255,0.08)' }} />

        {/* Environment indicator */}
        {sidebarOpen && (
          <Box sx={{ px: 2, py: 1.5 }}>
            <Typography sx={{ fontSize: '0.65rem', color: '#4A5568', letterSpacing: '0.12em', textTransform: 'uppercase', mb: 0.5 }}>
              Active Environment
            </Typography>
            {['DEV', 'QAS', 'PROD'].map((env) => (
              <Box key={env} sx={{
                display: 'flex', alignItems: 'center', gap: 1, py: 0.4,
                opacity: env === 'QAS' ? 1 : 0.4,
              }}>
                <Circle sx={{ fontSize: 8, color: ENV_COLORS[env] }} />
                <Typography sx={{ fontSize: '0.75rem', color: ENV_COLORS[env], fontWeight: 600 }}>
                  {env}
                </Typography>
                {env === 'QAS' && (
                  <Chip label="Active" size="small" sx={{
                    height: 16, fontSize: '0.6rem', ml: 'auto',
                    bgcolor: 'rgba(0,214,143,0.12)', color: '#00D68F',
                  }} />
                )}
              </Box>
            ))}
          </Box>
        )}

        <Divider sx={{ borderColor: 'rgba(0,180,255,0.08)' }} />

        {/* Nav */}
        <List sx={{ px: 1, py: 1, flexGrow: 1 }}>
          {NAV_ITEMS.map((item) => {
            const active = location.pathname.startsWith(item.path);
            return (
              <Tooltip key={item.path} title={!sidebarOpen ? item.label : ''} placement="right">
                <ListItem disablePadding sx={{ mb: 0.5 }}>
                  <ListItemButton
                    onClick={() => navigate(item.path)}
                    sx={{
                      borderRadius: '8px',
                      minHeight: 44,
                      px: sidebarOpen ? 1.5 : 1,
                      justifyContent: sidebarOpen ? 'flex-start' : 'center',
                      bgcolor: active ? 'rgba(0,180,255,0.12)' : 'transparent',
                      '&:hover': { bgcolor: 'rgba(0,180,255,0.08)' },
                      transition: 'all 0.15s',
                      position: 'relative',
                      overflow: 'hidden',
                      ...(active && {
                        '&::before': {
                          content: '""',
                          position: 'absolute',
                          left: 0, top: '15%', bottom: '15%',
                          width: 3, borderRadius: '0 3px 3px 0',
                          bgcolor: '#00B4FF',
                        },
                      }),
                    }}
                  >
                    <ListItemIcon sx={{
                      minWidth: sidebarOpen ? 36 : 'auto',
                      color: active ? '#00B4FF' : '#7A8BA8',
                      justifyContent: 'center',
                    }}>
                      {item.icon}
                    </ListItemIcon>
                    {sidebarOpen && (
                      <ListItemText
                        primary={item.label}
                        primaryTypographyProps={{
                          fontSize: '0.85rem',
                          fontWeight: active ? 600 : 400,
                          color: active ? '#E8F0FF' : '#7A8BA8',
                        }}
                      />
                    )}
                    {sidebarOpen && item.badge && (
                      <Chip label={item.badge} size="small" sx={{
                        height: 18, fontSize: '0.6rem',
                        background: 'linear-gradient(135deg, #00B4FF, #7B2FBE)',
                        color: '#fff',
                      }} />
                    )}
                  </ListItemButton>
                </ListItem>
              </Tooltip>
            );
          })}
        </List>

        <Divider sx={{ borderColor: 'rgba(0,180,255,0.08)' }} />

        {/* User + Logout */}
        <Box sx={{ p: 1.5, display: 'flex', alignItems: 'center', gap: 1.5 }}>
          <Avatar sx={{ width: 32, height: 32, bgcolor: 'rgba(0,180,255,0.2)', color: '#00B4FF', fontSize: '0.75rem', fontWeight: 700 }}>
            EL
          </Avatar>
          {sidebarOpen && (
            <Box sx={{ flexGrow: 1 }}>
              <Typography sx={{ fontSize: '0.8rem', fontWeight: 600, color: '#E8F0FF', lineHeight: 1.2 }}>Admin</Typography>
              <Typography sx={{ fontSize: '0.65rem', color: '#4A5568' }}>earthlink.iq</Typography>
            </Box>
          )}
          <Tooltip title="Logout">
            <IconButton size="small" onClick={logout} sx={{ color: '#7A8BA8' }}>
              <PowerSettingsNew fontSize="small" />
            </IconButton>
          </Tooltip>
        </Box>
      </Drawer>

      {/* Main Content */}
      <Box sx={{
        flexGrow: 1, display: 'flex', flexDirection: 'column',
        overflow: 'hidden', transition: 'margin 0.25s',
      }}>
        <Box sx={{ flexGrow: 1, overflow: 'auto', p: 3 }}>
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}
