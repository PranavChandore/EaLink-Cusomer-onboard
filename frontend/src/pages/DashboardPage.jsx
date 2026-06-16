import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Grid, Card, CardContent, Typography, Chip,
  Button, LinearProgress, CircularProgress, Divider,
} from '@mui/material';
import {
  Bolt, PlayArrow, CheckCircle, Error, HourglassEmpty,
  TrendingUp, Speed, Groups, AccountTree, ChevronRight,
} from '@mui/icons-material';
import { executionsApi, customersApi } from '../services/api';
import { format } from 'date-fns';

const StatCard = ({ label, value, icon, color, sub }) => (
  <Card sx={{ height: '100%' }}>
    <CardContent sx={{ p: 2.5 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <Box>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.75rem', textTransform: 'uppercase', letterSpacing: '0.08em', mb: 0.5 }}>
            {label}
          </Typography>
          <Typography variant="h3" fontWeight={800} sx={{ color, lineHeight: 1, mb: 0.5 }}>
            {value ?? '—'}
          </Typography>
          {sub && <Typography sx={{ fontSize: '0.75rem', color: '#4A5568' }}>{sub}</Typography>}
        </Box>
        <Box sx={{
          width: 44, height: 44, borderRadius: '12px',
          bgcolor: `${color}18`, display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}>
          {icon}
        </Box>
      </Box>
    </CardContent>
  </Card>
);

const STATUS_COLORS = {
  RUNNING: '#00B4FF', COMPLETED: '#00D68F', FAILED: '#FF4D6D', PENDING: '#FFAA00', ABORTED: '#7A8BA8',
};
const ENV_COLORS = { DEV: '#4FC3F7', QAS: '#00D68F', PROD: '#FF4D6D' };

export default function DashboardPage() {
  const navigate = useNavigate();
  const [exStats, setExStats] = useState(null);
  const [custStats, setCustStats] = useState(null);
  const [executions, setExecutions] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      const [es, cs, ex] = await Promise.all([
        executionsApi.stats(),
        customersApi.stats(),
        executionsApi.list({ limit: 10 }),
      ]);
      setExStats(es.data);
      setCustStats(cs.data);
      setExecutions(ex.data.items || []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, []);

  return (
    <Box className="animate-fade-in">
      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 3 }}>
        <Box>
          <Typography variant="h4" fontWeight={800} sx={{ lineHeight: 1.1 }}>
            <span style={{ color: '#E8F0FF' }}>Dashboard </span>
            <span style={{ background: 'linear-gradient(135deg, #00B4FF, #7B2FBE)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
              Control
            </span>
          </Typography>
          <Typography sx={{ color: '#7A8BA8', mt: 0.5, fontSize: '0.85rem' }}>
            EarthLink Automation Platform — Bulk API Execution Hub
          </Typography>
        </Box>
        <Button
          variant="contained"
          startIcon={<PlayArrow />}
          onClick={() => navigate('/workflow')}
          sx={{ borderRadius: '10px', px: 3 }}
        >
          New Execution
        </Button>
      </Box>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
          <CircularProgress sx={{ color: '#00B4FF' }} />
        </Box>
      ) : (
        <>
          {/* Stats Grid */}
          <Grid container spacing={2} sx={{ mb: 3 }}>
            <Grid item xs={6} md={3}>
              <StatCard label="Total Executions" value={exStats?.total} icon={<Bolt sx={{ color: '#00B4FF', fontSize: 22 }} />} color="#00B4FF" />
            </Grid>
            <Grid item xs={6} md={3}>
              <StatCard label="Running" value={exStats?.running} icon={<Speed sx={{ color: '#FFAA00', fontSize: 22 }} />} color="#FFAA00" sub="active now" />
            </Grid>
            <Grid item xs={6} md={3}>
              <StatCard label="Completed" value={exStats?.completed} icon={<CheckCircle sx={{ color: '#00D68F', fontSize: 22 }} />} color="#00D68F" />
            </Grid>
            <Grid item xs={6} md={3}>
              <StatCard label="Customers" value={custStats?.total} icon={<Groups sx={{ color: '#7B2FBE', fontSize: 22 }} />} color="#7B2FBE" sub={`${custStats?.active || 0} active`} />
            </Grid>
          </Grid>

          {/* Customer Breakdown */}
          <Grid container spacing={2} sx={{ mb: 3 }}>
            <Grid item xs={12} md={4}>
              <Card sx={{ height: '100%' }}>
                <CardContent sx={{ p: 2.5 }}>
                  <Typography variant="overline" sx={{ color: '#7A8BA8' }}>Customer Status</Typography>
                  <Box sx={{ mt: 2 }}>
                    {[
                      { label: 'Active', value: custStats?.active, color: '#00D68F' },
                      { label: 'Failed', value: custStats?.failed, color: '#FF4D6D' },
                      { label: 'Pending', value: custStats?.pending, color: '#FFAA00' },
                    ].map(({ label, value, color }) => (
                      <Box key={label} sx={{ mb: 1.5 }}>
                        <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.5 }}>
                          <Typography sx={{ fontSize: '0.8rem', color: '#7A8BA8' }}>{label}</Typography>
                          <Typography sx={{ fontSize: '0.8rem', fontWeight: 700, color }}>{value ?? 0}</Typography>
                        </Box>
                        <LinearProgress
                          variant="determinate"
                          value={custStats?.total ? Math.round(((value ?? 0) / custStats.total) * 100) : 0}
                          sx={{ height: 4, borderRadius: 2, bgcolor: 'rgba(255,255,255,0.05)', '& .MuiLinearProgress-bar': { bgcolor: color } }}
                        />
                      </Box>
                    ))}
                  </Box>
                </CardContent>
              </Card>
            </Grid>

            {/* Quick Actions */}
            <Grid item xs={12} md={8}>
              <Card>
                <CardContent sx={{ p: 2.5 }}>
                  <Typography variant="overline" sx={{ color: '#7A8BA8' }}>Quick Actions</Typography>
                  <Grid container spacing={1.5} sx={{ mt: 0.5 }}>
                    {[
                      { label: 'Full Workflow', desc: 'Onboard → Topup → Purchase → Renew', icon: <AccountTree />, color: '#00B4FF', action: () => navigate('/workflow') },
                      { label: 'Plan Renew Only', desc: 'WAIT 120s → PLAN_RENEW template', icon: <Bolt />, color: '#00D68F', action: () => navigate('/workflow?template=plan_renew') },
                      { label: 'View Customers', desc: `${custStats?.total || 0} in inventory`, icon: <Groups />, color: '#7B2FBE', action: () => navigate('/customers') },
                      { label: 'AI Command', desc: 'Natural language workflow', icon: <Speed />, color: '#FFAA00', action: () => navigate('/ai') },
                    ].map(({ label, desc, icon, color, action }) => (
                      <Grid item xs={6} key={label}>
                        <Box
                          onClick={action}
                          sx={{
                            p: 2, borderRadius: '10px', cursor: 'pointer',
                            border: `1px solid ${color}25`,
                            bgcolor: `${color}08`,
                            transition: 'all 0.2s',
                            '&:hover': { bgcolor: `${color}15`, borderColor: `${color}50`, transform: 'translateY(-2px)' },
                          }}
                        >
                          <Box sx={{ color, mb: 1 }}>{icon}</Box>
                          <Typography sx={{ fontWeight: 700, fontSize: '0.85rem', color: '#E8F0FF' }}>{label}</Typography>
                          <Typography sx={{ fontSize: '0.72rem', color: '#7A8BA8', mt: 0.3 }}>{desc}</Typography>
                        </Box>
                      </Grid>
                    ))}
                  </Grid>
                </CardContent>
              </Card>
            </Grid>
          </Grid>

          {/* Recent Executions */}
          <Card>
            <CardContent sx={{ p: 2.5 }}>
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
                <Typography variant="overline" sx={{ color: '#7A8BA8' }}>Recent Executions</Typography>
                <Button size="small" endIcon={<ChevronRight />} onClick={() => navigate('/reports')} sx={{ fontSize: '0.75rem' }}>
                  View All
                </Button>
              </Box>

              {executions.length === 0 ? (
                <Box sx={{ textAlign: 'center', py: 4, color: '#4A5568' }}>
                  <HourglassEmpty sx={{ fontSize: 40, mb: 1, opacity: 0.5 }} />
                  <Typography>No executions yet. Build your first workflow!</Typography>
                </Box>
              ) : (
                executions.map((ex, i) => (
                  <Box key={ex.id}>
                    {i > 0 && <Divider sx={{ borderColor: 'rgba(0,180,255,0.06)', my: 1 }} />}
                    <Box
                      sx={{
                        display: 'flex', alignItems: 'center', gap: 2, py: 1, px: 1,
                        borderRadius: '8px', cursor: 'pointer',
                        '&:hover': { bgcolor: 'rgba(0,180,255,0.04)' },
                      }}
                      onClick={() => navigate(`/execution/${ex.id}`)}
                    >
                      <Box sx={{
                        width: 8, height: 8, borderRadius: '50%',
                        bgcolor: STATUS_COLORS[ex.status] || '#7A8BA8',
                        flexShrink: 0,
                        ...(ex.status === 'RUNNING' && { animation: 'pulse-glow 1.5s ease-in-out infinite' }),
                      }} />
                      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                        <Typography sx={{ fontWeight: 600, fontSize: '0.85rem', color: '#E8F0FF' }} noWrap>
                          {ex.name}
                        </Typography>
                        <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>
                          {ex.created_at ? format(new Date(ex.created_at), 'MMM dd HH:mm') : ''}
                        </Typography>
                      </Box>
                      <Chip label={ex.environment} size="small" sx={{
                        height: 20, fontSize: '0.65rem', fontWeight: 700,
                        bgcolor: `${ENV_COLORS[ex.environment]}18`,
                        color: ENV_COLORS[ex.environment],
                        border: `1px solid ${ENV_COLORS[ex.environment]}30`,
                      }} />
                      <Box sx={{ textAlign: 'right', flexShrink: 0 }}>
                        <Typography sx={{ fontSize: '0.75rem', fontWeight: 700, color: '#00D68F' }}>
                          ✓ {ex.success_count}
                        </Typography>
                        <Typography sx={{ fontSize: '0.72rem', color: '#FF4D6D' }}>
                          ✗ {ex.failure_count}
                        </Typography>
                      </Box>
                      <Chip
                        label={ex.status}
                        size="small"
                        sx={{
                          height: 20, fontSize: '0.65rem', fontWeight: 700,
                          bgcolor: `${STATUS_COLORS[ex.status]}18`,
                          color: STATUS_COLORS[ex.status],
                        }}
                      />
                    </Box>
                  </Box>
                ))
              )}
            </CardContent>
          </Card>
        </>
      )}
    </Box>
  );
}
