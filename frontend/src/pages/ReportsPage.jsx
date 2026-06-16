import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, Typography, Button, Chip,
  IconButton, Grid, FormControl, InputLabel, Select,
  MenuItem, TextField, CircularProgress, Alert, Divider,
} from '@mui/material';
import {
  Download, Visibility, Refresh, FilterList,
  CheckCircle, Error, HourglassEmpty,
} from '@mui/icons-material';
import { executionsApi, reportsApi } from '../services/api';
import { format } from 'date-fns';
import toast from 'react-hot-toast';

const STATUS_COLORS = {
  RUNNING: '#00B4FF', COMPLETED: '#00D68F', FAILED: '#FF4D6D',
  PENDING: '#FFAA00', ABORTED: '#7A8BA8',
};
const ENV_COLORS = { DEV: '#4FC3F7', QAS: '#00D68F', PROD: '#FF4D6D' };

export default function ReportsPage() {
  const navigate = useNavigate();
  const [executions, setExecutions] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [envFilter, setEnvFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [exporting, setExporting] = useState({});

  const load = async () => {
    setLoading(true);
    try {
      const params = { limit: 50 };
      if (envFilter) params.environment = envFilter;
      if (statusFilter) params.status = statusFilter;
      const r = await executionsApi.list(params);
      setExecutions(r.data.items || []);
      setTotal(r.data.total || 0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [envFilter, statusFilter]);

  const handleExport = async (executionId, fmt) => {
    setExporting({ ...exporting, [`${executionId}_${fmt}`]: true });
    try {
      const r = await reportsApi.export(executionId, fmt);
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `execution_${executionId.slice(0, 8)}.${fmt === 'excel' ? 'xlsx' : fmt}`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success(`${fmt.toUpperCase()} exported!`);
    } catch {
      toast.error(`Export failed`);
    } finally {
      setExporting({ ...exporting, [`${executionId}_${fmt}`]: false });
    }
  };

  const successRate = (ex) => {
    if (!ex.total_requests) return null;
    return Math.round((ex.success_count / ex.total_requests) * 100);
  };

  return (
    <Box className="animate-fade-in">
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 3 }}>
        <Box>
          <Typography variant="h5" fontWeight={800}>Reports & Audit Trail</Typography>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.82rem', mt: 0.3 }}>
            {total} executions in history
          </Typography>
        </Box>
        <IconButton onClick={load} sx={{ color: '#7A8BA8' }}>
          <Refresh />
        </IconButton>
      </Box>

      {/* Filters */}
      <Box sx={{ display: 'flex', gap: 1.5, mb: 2.5 }}>
        <FormControl size="small" sx={{ minWidth: 130 }}>
          <InputLabel>Environment</InputLabel>
          <Select value={envFilter} label="Environment" onChange={(e) => setEnvFilter(e.target.value)}>
            <MenuItem value="">All</MenuItem>
            <MenuItem value="DEV">DEV</MenuItem>
            <MenuItem value="QAS">QAS</MenuItem>
            <MenuItem value="PROD">PROD</MenuItem>
          </Select>
        </FormControl>
        <FormControl size="small" sx={{ minWidth: 130 }}>
          <InputLabel>Status</InputLabel>
          <Select value={statusFilter} label="Status" onChange={(e) => setStatusFilter(e.target.value)}>
            <MenuItem value="">All</MenuItem>
            <MenuItem value="RUNNING">Running</MenuItem>
            <MenuItem value="COMPLETED">Completed</MenuItem>
            <MenuItem value="FAILED">Failed</MenuItem>
            <MenuItem value="ABORTED">Aborted</MenuItem>
          </Select>
        </FormControl>
      </Box>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 6 }}>
          <CircularProgress sx={{ color: '#00B4FF' }} />
        </Box>
      ) : executions.length === 0 ? (
        <Box sx={{ textAlign: 'center', py: 8, color: '#4A5568' }}>
          <HourglassEmpty sx={{ fontSize: 48, mb: 1, opacity: 0.3 }} />
          <Typography>No executions match the filter</Typography>
        </Box>
      ) : (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          {executions.map((ex) => {
            const rate = successRate(ex);
            return (
              <Card key={ex.id} sx={{
                transition: 'all 0.2s',
                '&:hover': { borderColor: 'rgba(0,180,255,0.25)', boxShadow: '0 0 20px rgba(0,180,255,0.08)' },
              }}>
                <CardContent sx={{ p: 2.5 }}>
                  <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 2 }}>
                    {/* Status dot */}
                    <Box sx={{
                      width: 10, height: 10, borderRadius: '50%', mt: 0.8, flexShrink: 0,
                      bgcolor: STATUS_COLORS[ex.status] || '#7A8BA8',
                      ...(ex.status === 'RUNNING' && { animation: 'pulse-glow 1.5s ease-in-out infinite' }),
                    }} />

                    {/* Main info */}
                    <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mb: 0.5, flexWrap: 'wrap' }}>
                        <Typography sx={{ fontWeight: 700, color: '#E8F0FF' }}>{ex.name}</Typography>
                        <Chip label={ex.environment} size="small" sx={{
                          height: 18, fontSize: '0.62rem', fontWeight: 700,
                          bgcolor: `${ENV_COLORS[ex.environment]}18`,
                          color: ENV_COLORS[ex.environment],
                        }} />
                        <Chip label={ex.status} size="small" sx={{
                          height: 18, fontSize: '0.62rem', fontWeight: 700,
                          bgcolor: `${STATUS_COLORS[ex.status]}18`,
                          color: STATUS_COLORS[ex.status],
                        }} />
                      </Box>

                      <Grid container spacing={2}>
                        <Grid item>
                          <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>Total</Typography>
                          <Typography sx={{ fontSize: '0.85rem', fontWeight: 700, color: '#E8F0FF' }}>{ex.total_requests}</Typography>
                        </Grid>
                        <Grid item>
                          <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>Success</Typography>
                          <Typography sx={{ fontSize: '0.85rem', fontWeight: 700, color: '#00D68F' }}>{ex.success_count}</Typography>
                        </Grid>
                        <Grid item>
                          <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>Failed</Typography>
                          <Typography sx={{ fontSize: '0.85rem', fontWeight: 700, color: '#FF4D6D' }}>{ex.failure_count}</Typography>
                        </Grid>
                        {rate !== null && (
                          <Grid item>
                            <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>Success Rate</Typography>
                            <Typography sx={{ fontSize: '0.85rem', fontWeight: 700, color: rate >= 80 ? '#00D68F' : rate >= 50 ? '#FFAA00' : '#FF4D6D' }}>
                              {rate}%
                            </Typography>
                          </Grid>
                        )}
                        {ex.avg_response_time_ms > 0 && (
                          <Grid item>
                            <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>Avg Response</Typography>
                            <Typography sx={{ fontSize: '0.85rem', fontWeight: 700, color: '#4FC3F7' }}>
                              {Math.round(ex.avg_response_time_ms)}ms
                            </Typography>
                          </Grid>
                        )}
                        <Grid item>
                          <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>Started</Typography>
                          <Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8' }}>
                            {ex.started_at ? format(new Date(ex.started_at), 'MMM dd HH:mm') : '—'}
                          </Typography>
                        </Grid>
                      </Grid>
                    </Box>

                    {/* Actions */}
                    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.8, flexShrink: 0 }}>
                      <Button
                        size="small" variant="outlined" startIcon={<Visibility />}
                        onClick={() => navigate(`/execution/${ex.id}`)}
                        sx={{ fontSize: '0.72rem', py: 0.5 }}
                      >
                        View
                      </Button>
                      {['excel', 'csv', 'pdf'].map((fmt) => (
                        <Button
                          key={fmt}
                          size="small" startIcon={<Download sx={{ fontSize: 14 }} />}
                          onClick={() => handleExport(ex.id, fmt)}
                          disabled={!!exporting[`${ex.id}_${fmt}`]}
                          sx={{
                            fontSize: '0.65rem', py: 0.4, textTransform: 'uppercase',
                            color: '#7A8BA8',
                            '&:hover': { color: '#00B4FF' },
                          }}
                        >
                          {fmt}
                        </Button>
                      ))}
                    </Box>
                  </Box>
                </CardContent>
              </Card>
            );
          })}
        </Box>
      )}
    </Box>
  );
}
