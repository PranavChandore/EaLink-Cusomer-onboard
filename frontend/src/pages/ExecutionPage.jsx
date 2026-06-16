import { useEffect, useState, useRef, useCallback, useMemo, memo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Box, Grid, Card, CardContent, Typography, Chip, Button, LinearProgress,
  CircularProgress, Alert, IconButton, Tooltip, Divider, Tab, Tabs,
  Dialog, DialogTitle, DialogContent, DialogActions,
} from '@mui/material';
import {
  Stop, Download, ArrowBack, CheckCircle, Error as ErrorIcon,
  Speed, Timer, TrendingUp, Refresh, Warning, FastForward,
} from '@mui/icons-material';
import { executionsApi, reportsApi } from '../services/api';
import { useExecutionStore } from '../store';
import { useExecutionWebSocket } from '../hooks/useExecutionWebSocket';
import { format } from 'date-fns';
import toast from 'react-hot-toast';

const STATUS_COLORS = {
  RUNNING: '#00B4FF', COMPLETED: '#00D68F', FAILED: '#FF4D6D',
  PENDING: '#FFAA00', ABORTED: '#7A8BA8',
};

const OP_COLORS = {
  ONBOARD: '#4FC3F7', WALLET_TOPUP: '#81C784', PLAN_PURCHASE: '#FFB74D',
  PLAN_RENEW: '#CE93D8', PLAN_CHANGE: '#F48FB1', PLAN_C_RENEW: '#80DEEA',
  REVERSAL: '#EF9A9A', WAIT: '#BCAAA4',
};

const OPERATION_META = {
  ONBOARD:       { color: '#4FC3F7', icon: '👤', label: 'Customer Onboard' },
  WALLET_TOPUP:  { color: '#81C784', icon: '💰', label: 'Wallet Top-Up' },
  PLAN_PURCHASE: { color: '#FFB74D', icon: '🛒', label: 'Plan Purchase' },
  PLAN_RENEW:    { color: '#CE93D8', icon: '🔄', label: 'Plan Renew' },
  PLAN_CHANGE:   { color: '#F48FB1', icon: '🔀', label: 'Plan Change' },
  PLAN_C_RENEW:  { color: '#80DEEA', icon: '⚡', label: 'Plan Change+Renew' },
  REVERSAL:      { color: '#EF9A9A', icon: '↩️', label: 'Reversal' },
  WAIT:          { color: '#BCAAA4', icon: '⏳', label: 'Wait / Delay' },
};

function StatBox({ label, value, sub, color = '#E8F0FF', icon }) {
  return (
    <Box sx={{ textAlign: 'center' }}>
      <Box sx={{ color, fontSize: 28, fontWeight: 800, lineHeight: 1 }}>{value ?? '—'}</Box>
      <Typography sx={{ fontSize: '0.7rem', color: '#7A8BA8', mt: 0.3 }}>{label}</Typography>
      {sub && <Typography sx={{ fontSize: '0.65rem', color: '#4A5568' }}>{sub}</Typography>}
    </Box>
  );
}

// ─── Per-step stat row shown in Workflow Steps tab ────────────────────────────
function StepStatRow({ step, index, stepStats, completedSteps = {} }) {
  const meta = OPERATION_META?.[step.type] || { color: '#7A8BA8', label: step.type };
  const stat = stepStats.find(
    (s) => s.operation === step.type && (s.step_index == null || s.step_index === index)
  );
  const waitDone = step.type === 'WAIT' && completedSteps[index]?.status === 'COMPLETED';

  return (
    <Box sx={{
      display: 'flex', alignItems: 'center', gap: 2, py: 1.5,
      borderBottom: '1px solid rgba(0,180,255,0.06)',
      flexWrap: 'wrap',
    }}>
      <Chip
        label={`Step ${index + 1}`}
        size="small"
        sx={{ height: 20, fontSize: '0.65rem', bgcolor: 'rgba(0,180,255,0.1)', color: '#00B4FF', flexShrink: 0 }}
      />
      <Chip
        label={step.type}
        size="small"
        sx={{ height: 20, fontSize: '0.65rem', bgcolor: `${meta.color}20`, color: meta.color, flexShrink: 0 }}
      />
      {step.count != null && (
        <Typography sx={{ fontSize: '0.78rem', color: '#E8F0FF' }}>
          Config Count: <strong>{step.count?.toLocaleString()}</strong>
        </Typography>
      )}
      {step.amount != null && (
        <Typography sx={{ fontSize: '0.78rem', color: '#E8F0FF' }}>
          Amount: <strong>{step.amount?.toLocaleString()} IQD</strong>
        </Typography>
      )}
      {step.duration_seconds != null && (
        <Typography sx={{ fontSize: '0.78rem', color: '#E8F0FF' }}>
          Duration: <strong>{step.duration_seconds}s</strong>
        </Typography>
      )}

      {waitDone && (
        <Box sx={{ display: 'flex', gap: 1, ml: 'auto', flexShrink: 0 }}>
          <Chip
            label="✅ Completed"
            size="small"
            sx={{ height: 20, fontSize: '0.65rem', bgcolor: 'rgba(0,214,143,0.12)', color: '#00D68F', fontWeight: 700 }}
          />
        </Box>
      )}

      {/* Live stats from step-stats API */}
      {stat && step.type !== 'WAIT' && (
        <Box sx={{ display: 'flex', gap: 1, ml: 'auto', flexShrink: 0 }}>
          <Chip
            label={`✅ ${stat.success}`}
            size="small"
            sx={{ height: 20, fontSize: '0.65rem', bgcolor: 'rgba(0,214,143,0.12)', color: '#00D68F' }}
          />
          <Chip
            label={`❌ ${stat.failed}`}
            size="small"
            sx={{ height: 20, fontSize: '0.65rem', bgcolor: 'rgba(255,77,109,0.12)', color: '#FF4D6D' }}
          />
          {stat.skipped > 0 && (
            <Chip
              label={`⏭ ${stat.skipped}`}
              size="small"
              sx={{ height: 20, fontSize: '0.65rem', bgcolor: 'rgba(122,139,168,0.12)', color: '#7A8BA8' }}
            />
          )}
          <Chip
            label={`Total: ${stat.total}`}
            size="small"
            sx={{ height: 20, fontSize: '0.65rem', bgcolor: 'rgba(0,180,255,0.08)', color: '#00B4FF' }}
          />
        </Box>
      )}
    </Box>
  );
}

const OVERALL_STATUS_COLORS = {
  SUCCESS: '#00D68F', FAILED: '#FF4D6D', PARTIAL: '#FFAA00', SKIPPED: '#7A8BA8',
};

// ─── Customer group (logs ordered by workflow step) ─────────────────────────
function CustomerLogGroup({ group, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen);
  const { customer_uid, summary, logs } = group;
  const statusColor = OVERALL_STATUS_COLORS[summary.overall_status] || '#7A8BA8';

  return (
    <Box sx={{ borderBottom: '1px solid rgba(0,180,255,0.08)' }}>
      <Box
        onClick={() => setOpen((v) => !v)}
        sx={{
          px: 2, py: 1.25, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 1.5,
          bgcolor: open ? 'rgba(0,180,255,0.04)' : 'transparent',
          '&:hover': { bgcolor: 'rgba(0,180,255,0.06)' },
        }}
      >
        <Typography sx={{ fontSize: '0.7rem', color: '#7A8BA8', width: 14 }}>{open ? '▼' : '▶'}</Typography>
        <Typography sx={{
          fontSize: '0.8rem', fontFamily: 'JetBrains Mono, monospace',
          fontWeight: 700, color: '#E8F0FF', minWidth: 100,
        }}>
          {customer_uid}
        </Typography>
        <Chip
          label={summary.overall_status}
          size="small"
          sx={{ height: 20, fontSize: '0.62rem', bgcolor: `${statusColor}18`, color: statusColor, fontWeight: 700 }}
        />
        <Chip label={`✅ ${summary.success}`} size="small" sx={{ height: 20, fontSize: '0.62rem', bgcolor: 'rgba(0,214,143,0.1)', color: '#00D68F' }} />
        <Chip label={`❌ ${summary.failed}`} size="small" sx={{ height: 20, fontSize: '0.62rem', bgcolor: 'rgba(255,77,109,0.1)', color: '#FF4D6D' }} />
        {summary.skipped > 0 && (
          <Chip label={`⏭ ${summary.skipped}`} size="small" sx={{ height: 20, fontSize: '0.62rem', bgcolor: 'rgba(122,139,168,0.1)', color: '#7A8BA8' }} />
        )}
        <Typography sx={{ fontSize: '0.68rem', color: '#4A5568', ml: 'auto' }}>
          {summary.total} step{summary.total !== 1 ? 's' : ''}
        </Typography>
      </Box>
      {open && logs.map((log) => <LogRow key={log.id} log={log} showStep />)}
    </Box>
  );
}

// ─── Log row ──────────────────────────────────────────────────────────────────
function LogRow({ log, showStep = false }) {
  const [expanded, setExpanded] = useState(false);
  const hasError = !!log.error_message && log.status !== 'SUCCESS';
  const hasNote = !!log.error_message && log.status === 'SUCCESS';
  const hasPayload = log.request_payload || log.response_payload;
  // Always allow expanding failed rows even without stored payload (show available info)
  const isExpandable = hasPayload || (log.status === 'FAILED' || log.status === 'SKIPPED');

  return (
    <Box
      sx={{
        px: 2, py: 1, borderBottom: '1px solid rgba(0,180,255,0.05)',
        cursor: isExpandable ? 'pointer' : 'default',
        '&:hover': isExpandable ? { bgcolor: 'rgba(0,180,255,0.03)' } : {},
      }}
      onClick={() => isExpandable && setExpanded((v) => !v)}
    >
      {/* Main row */}
      <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
        <Box sx={{
          width: 8, height: 8, borderRadius: '50%', flexShrink: 0,
          bgcolor: log.status === 'SUCCESS' ? '#00D68F'
                 : log.status === 'FAILED' ? '#FF4D6D'
                 : log.status === 'SKIPPED' ? '#7A8BA8'
                 : '#FFAA00',
        }} />
        {showStep ? (
          <Typography sx={{ fontSize: '0.68rem', color: '#4A5568', minWidth: 120, flexShrink: 0 }} noWrap>
            {log.step_name || (log.step_index != null && log.step_index >= 0 ? `Step ${log.step_index + 1}` : '—')}
          </Typography>
        ) : (
          <Typography sx={{ fontSize: '0.73rem', fontFamily: 'JetBrains Mono, monospace', color: '#7A8BA8', width: 90, flexShrink: 0 }} noWrap>
            {log.customer_uid}
          </Typography>
        )}
        <Chip label={log.operation} size="small" sx={{
          height: 18, fontSize: '0.6rem',
          bgcolor: `${OP_COLORS[log.operation] || '#7A8BA8'}20`,
          color: OP_COLORS[log.operation] || '#7A8BA8',
          flexShrink: 0,
        }} />
        <Chip
          label={log.status}
          size="small"
          sx={{
            height: 18, fontSize: '0.6rem', flexShrink: 0,
            bgcolor: log.status === 'SUCCESS' ? 'rgba(0,214,143,0.12)'
                   : log.status === 'SKIPPED' ? 'rgba(122,139,168,0.12)'
                   : 'rgba(255,77,109,0.12)',
            color: log.status === 'SUCCESS' ? '#00D68F'
                 : log.status === 'SKIPPED' ? '#7A8BA8'
                 : '#FF4D6D',
          }}
        />
        <Typography sx={{ fontSize: '0.7rem', color: '#4A5568', flexShrink: 0 }}>
          HTTP {log.status_code}
          {log.response_code != null && ` / responseCode=${log.response_code}`}
          {' · '}{log.execution_time_ms}ms
        </Typography>
        {isExpandable && (
          <Typography sx={{ fontSize: '0.62rem', color: '#4A5568', flexShrink: 0 }}>
            {expanded ? '▲ collapse' : '▼ expand'}
          </Typography>
        )}
        <Typography sx={{ fontSize: '0.65rem', color: '#4A5568', flexShrink: 0, ml: 'auto' }}>
          {log.timestamp ? format(new Date(log.timestamp), 'HH:mm:ss') : ''}
        </Typography>
      </Box>
      {hasError && (
        <Box sx={{ mt: 0.5, pl: showStep ? 2 : 3, pr: 2 }}>
          <Typography sx={{
            fontSize: '0.75rem', color: '#FF4D6D', fontFamily: 'JetBrains Mono, monospace',
            wordBreak: 'break-word', whiteSpace: 'pre-wrap',
          }}>
            {log.status === 'SKIPPED' ? 'Reason' : 'Error'}: {log.error_message}
          </Typography>
        </Box>
      )}
      {hasNote && (
        <Box sx={{ mt: 0.5, pl: showStep ? 2 : 3, pr: 2 }}>
          <Typography sx={{
            fontSize: '0.75rem', color: '#00B4FF', fontFamily: 'JetBrains Mono, monospace',
            wordBreak: 'break-word', whiteSpace: 'pre-wrap',
          }}>
            Note: {log.error_message}
          </Typography>
        </Box>
      )}
      {/* Expanded payload */}
      {expanded && (
        <Box sx={{ mt: 1, pl: 3, display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          {log.request_payload ? (
            <Box sx={{ flex: 1, minWidth: 280 }}>
              <Typography sx={{ fontSize: '0.68rem', color: '#7A8BA8', mb: 0.5, fontWeight: 600 }}>Request Payload</Typography>
              <Box sx={{
                bgcolor: 'rgba(0,0,0,0.3)', borderRadius: '6px', p: 1,
                fontFamily: 'JetBrains Mono, monospace', fontSize: '0.65rem', color: '#81C784',
                maxHeight: 200, overflow: 'auto',
              }}>
                <pre style={{ margin: 0 }}>{JSON.stringify(log.request_payload, null, 2)}</pre>
              </Box>
            </Box>
          ) : null}
          {log.response_payload ? (
            <Box sx={{ flex: 1, minWidth: 280 }}>
              <Typography sx={{ fontSize: '0.68rem', color: '#7A8BA8', mb: 0.5, fontWeight: 600 }}>Response Payload</Typography>
              <Box sx={{
                bgcolor: 'rgba(0,0,0,0.3)', borderRadius: '6px', p: 1,
                fontFamily: 'JetBrains Mono, monospace', fontSize: '0.65rem',
                color: log.status === 'SUCCESS' ? '#00D68F' : '#FF4D6D',
                maxHeight: 200, overflow: 'auto',
              }}>
                <pre style={{ margin: 0 }}>{JSON.stringify(log.response_payload, null, 2)}</pre>
              </Box>
            </Box>
          ) : !log.request_payload ? (
            <Box sx={{ flex: 1 }}>
              <Typography sx={{ fontSize: '0.7rem', color: '#4A5568', fontStyle: 'italic' }}>
                No payload data stored for this log entry. The operation may have been skipped before sending a request.
              </Typography>
            </Box>
          ) : null}
        </Box>
      )}
    </Box>
  );
}

function parseUTC(dateStr) {
  if (!dateStr) return null;
  if (typeof dateStr !== 'string') return new Date(dateStr);
  if (!dateStr.endsWith('Z') && !dateStr.includes('+') && !dateStr.match(/-\d{2}:\d{2}$/)) {
    return new Date(dateStr + 'Z');
  }
  return new Date(dateStr);
}

function getDurationString(startedAt, completedAt) {
  if (!startedAt) return '—';
  const start = parseUTC(startedAt);
  const end = completedAt ? parseUTC(completedAt) : new Date();
  if (isNaN(start.getTime()) || isNaN(end.getTime())) return '—';
  const diffMs = end - start;
  if (diffMs < 0) return '0s';
  const diffSecs = Math.floor(diffMs / 1000);
  const mins = Math.floor(diffSecs / 60);
  const secs = diffSecs % 60;
  if (mins > 0) {
    return `${mins}m ${secs}s`;
  }
  return `${secs}s`;
}

// ─── Pure helper — lives at module level so it never changes reference ─────────
function _formatLiveEvent(ev) {
  if (ev.type === 'auth.token') {
    return ev.status === 'SUCCESS'
      ? `🔑 Token OK for ${ev.environment} (${ev.execution_time_ms ?? '?'}ms)`
      : `🔑 Token FAILED for ${ev.environment}: ${ev.error || ev.message}`;
  }
  if (ev.type === 'phases.skipped') return `⏭ ${ev.reason}`;
  if (ev.type === 'step.progress') {
    return `[${ev.step_type}] ${ev.customer_uid} → ${ev.customer_status} (${ev.completed}/${ev.total}) — ${ev.avg_ms}ms`;
  }
  if (ev.type === 'step.waiting') {
    return `⏳ WAIT ${ev.remaining_seconds}s remaining of ${ev.duration_seconds}s`;
  }
  if (ev.type === 'step.waiting.done') {
    return `✅ WAIT completed (${ev.duration_seconds}s) — continuing to next step`;
  }
  if (ev.type === 'step.completed' && ev.step_type === 'WAIT') {
    return `✅ Step ${(ev.step_index ?? 0) + 1} WAIT completed`;
  }
  if (ev.type === 'step.retry') {
    return `🔁 Retry ${ev.step_type} for ${ev.customer_uid} (attempt ${ev.attempt}/${ev.max_attempts}) in ${ev.wait_seconds}s — ${ev.reason}`;
  }
  if (ev.type === 'execution.completed') return `✅ EXECUTION COMPLETED — ${ev.success} success, ${ev.failed} failed`;
  if (ev.type === 'execution.aborted') return `🛑 ABORTED — ${ev.success} success, ${ev.failed} failed`;
  if (ev.type === 'hana.polling') {
    return `🔍 Fetching HANA contracts for ${ev.count} customers${ev.already_resolved ? ` (${ev.already_resolved} already resolved)` : ''}...`;
  }
  if (ev.customer_status === 'SKIPPED') return `[${ev.step_type}] ${ev.customer_uid} → SKIPPED (${ev.completed}/${ev.total})`;
  if (ev.type === 'step.started') return `▶ Step started: ${ev.step_type} (${ev.count ?? 0} customers)`;
  if (ev.type === 'step.completed') return `✓ Step done: ${ev.step_type} — ✅${ev.success} ❌${ev.failed}`;
  return JSON.stringify(ev);
}

// ─── Memoized event row — only re-renders when the event object itself changes ─
const LiveEventRow = memo(function LiveEventRow({ ev, index }) {
  const text = _formatLiveEvent(ev);
  const dotColor = ev.customer_status === 'SUCCESS' ? '#00D68F'
    : ev.customer_status === 'FAILED' ? '#FF4D6D'
    : ev.customer_status === 'SKIPPED' ? '#7A8BA8'
    : ev.type === 'step.waiting' ? '#FFAA00'
    : (ev.type === 'step.waiting.done' || (ev.type === 'step.completed' && ev.step_type === 'WAIT')) ? '#00D68F'
    : ev.type === 'step.retry' ? '#FFAA00'
    : ev.type === 'execution.completed' ? '#00D68F'
    : '#00B4FF';
  const textColor = (ev.type === 'execution.completed' || ev.type === 'step.waiting.done') ? '#00D68F'
    : ev.type === 'step.retry' ? '#FFAA00'
    : ev.type?.includes('failed') ? '#FF4D6D'
    : '#7A8BA8';
  return (
    <Box key={ev.id || index} sx={{
      px: 2, py: 1.2,
      borderBottom: '1px solid rgba(0,180,255,0.05)',
      display: 'flex', gap: 2, alignItems: 'center',
      '&:hover': { bgcolor: 'rgba(0,180,255,0.03)' },
    }}>
      <Box sx={{ width: 8, height: 8, borderRadius: '50%', flexShrink: 0, bgcolor: dotColor }} />
      <Typography sx={{
        fontSize: '0.73rem', fontFamily: 'JetBrains Mono, monospace',
        color: textColor, flexGrow: 1,
      }}>
        {text}
      </Typography>
      {ev.step_type && (
        <Chip label={ev.step_type} size="small" sx={{
          height: 18, fontSize: '0.6rem',
          bgcolor: `${OP_COLORS[ev.step_type]}20`,
          color: OP_COLORS[ev.step_type],
          flexShrink: 0,
        }} />
      )}
    </Box>
  );
});

export default function ExecutionPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [execution, setExecution] = useState(null);
  const [logGroups, setLogGroups] = useState([]);
  const [logsTotal, setLogsTotal] = useState(0);
  const [stepStats, setStepStats] = useState([]);
  const [tab, setTab] = useState(0);
  const [logFilter, setLogFilter] = useState(null); // null = all ops
  const [loading, setLoading] = useState(true);
  const [aborting, setAborting] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [skippingWait, setSkippingWait] = useState(false);
  const [abortDialogOpen, setAbortDialogOpen] = useState(false);
  const [completionDialogOpen, setCompletionDialogOpen] = useState(false);
  const [eventsOrder, setEventsOrder] = useState('desc');
  const { liveStats: storeLiveStats, liveEvents: storeLiveEvents, liveExecutionId } = useExecutionStore();
  const liveStats = liveExecutionId === id ? storeLiveStats : {};
  const liveEvents = liveExecutionId === id ? storeLiveEvents : [];
  const eventsEndRef = useRef(null);
  const completionShownRef = useRef(false);

  useExecutionWebSocket(id);

  const reusedCount = useMemo(() => {
    let count = 0;
    for (const g of logGroups) {
      if (g.logs) {
        for (const l of g.logs) {
          if (l.status === 'SUCCESS' && l.error_message === 'Reused success from parent execution') {
            count++;
          }
        }
      }
    }
    return count;
  }, [logGroups]);

  const loadExecution = useCallback(async () => {
    try {
      const r = await executionsApi.get(id);
      setExecution(r.data);
    } catch {}
  }, [id]);

  const loadLogs = useCallback(async () => {
    try {
      const r = await reportsApi.preview(id);
      setLogGroups(r.data.groups || []);
      setLogsTotal(r.data.groups?.reduce((n, g) => n + (g.logs?.length || 0), 0) || 0);
    } catch {}
  }, [id]);

  const loadStepStats = useCallback(async () => {
    try {
      const r = await executionsApi.stepStats(id);
      setStepStats(r.data.items || []);
    } catch {}
  }, [id]);

  useEffect(() => {
    completionShownRef.current = false;
    setCompletionDialogOpen(false);
    setLoading(true);
    Promise.all([loadExecution(), loadLogs(), loadStepStats()]).finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    const isCurrentlyRunning = (liveStats.status || execution?.status) === 'RUNNING';
    const t = setInterval(() => {
      loadExecution();
      loadStepStats();
      if (tab === 1 || isCurrentlyRunning) loadLogs();
    }, 5000);
    return () => clearInterval(t);
  }, [id, tab, execution?.status, liveStats?.status]);

  useEffect(() => {
    if (tab === 1) loadLogs();
  }, [tab]);

  const filteredGroups = useMemo(() => {
    if (!logFilter) return logGroups;
    return logGroups
      .map((g) => ({
        ...g,
        logs: g.logs.filter((l) => l.operation === logFilter),
      }))
      .filter((g) => g.logs.length > 0);
  }, [logGroups, logFilter]);

  const handleRetryFailed = async () => {
    setRetrying(true);
    try {
      const res = await executionsApi.retry(id);
      navigate(`/execution/${res.data.id}`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Retry failed');
    } finally {
      setRetrying(false);
    }
  };

  const handleSkipWait = async () => {
    setSkippingWait(true);
    try {
      await executionsApi.skipWait(id);
      toast.success('Bypassing wait step...');
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Failed to skip wait');
    } finally {
      setSkippingWait(false);
    }
  };

  useEffect(() => {
    if (eventsEndRef.current && eventsOrder === 'asc') {
      eventsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [liveEvents, eventsOrder]);

  useEffect(() => {
    const st = liveStats.status || execution?.status;
    if ((st === 'COMPLETED' || st === 'FAILED' || st === 'ABORTED') && !completionShownRef.current) {
      completionShownRef.current = true;
      setCompletionDialogOpen(true);
      // Wait 800ms to allow the backend database transaction to fully commit
      setTimeout(() => {
        loadExecution();
        loadStepStats();
        loadLogs();
      }, 800);
    }
  }, [liveStats.status, execution?.status, loadExecution, loadStepStats, loadLogs]);


  const orderedEvents = eventsOrder === 'desc' ? liveEvents : [...liveEvents].reverse();


  const handleAbortConfirm = async () => {
    setAbortDialogOpen(false);
    setAborting(true);
    try {
      await executionsApi.abort(id);
      await loadExecution();
    } finally {
      setAborting(false);
    }
  };

  const handleExport = async (fmt) => {
    try {
      const r = await reportsApi.export(id, fmt);
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `execution_${id.slice(0, 8)}.${fmt === 'excel' ? 'xlsx' : fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {}
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress sx={{ color: '#00B4FF' }} />
      </Box>
    );
  }

  if (!execution) return <Alert severity="error">Execution not found</Alert>;

  const status = liveStats.status || execution.status;
  const isRunning = status === 'RUNNING';
  const total = execution.total_requests || 0;
  const success = liveStats.success ?? execution.success_count ?? 0;
  const failed = liveStats.failed ?? execution.failure_count ?? 0;
  const completed = success + failed;
  const progress = total > 0 ? Math.round((completed / total) * 100) : 0;

  // Build distinct operation list for filter tabs
  const allOps = [...new Set(stepStats.map((s) => s.operation))];

  return (
    <Box className="animate-fade-in">
      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 3 }}>
        <IconButton onClick={() => navigate('/dashboard')} sx={{ color: '#7A8BA8' }}>
          <ArrowBack />
        </IconButton>
        <Box sx={{ flexGrow: 1 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
            <Typography variant="h5" fontWeight={800}>{execution.name}</Typography>
            <Chip
              label={status}
              size="small"
              sx={{
                bgcolor: `${STATUS_COLORS[status]}20`,
                color: STATUS_COLORS[status],
                fontWeight: 700,
                ...(isRunning && { animation: 'pulse-glow 1.5s ease-in-out infinite' }),
              }}
            />
          </Box>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.8rem', mt: 0.5 }}>
            <strong>Environment:</strong> {execution.environment} · <strong>ID:</strong> {id.slice(0, 8)}
          </Typography>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.8rem', mt: 0.5 }}>
            <strong>Start:</strong> {execution.started_at ? format(parseUTC(execution.started_at), 'yyyy-MM-dd HH:mm:ss') : 'pending'}
            {execution.completed_at && ` · `}
            {execution.completed_at && <span><strong>End:</strong> {format(parseUTC(execution.completed_at), 'yyyy-MM-dd HH:mm:ss')}</span>}
            {execution.started_at && ` · `}
            {execution.started_at && <span><strong>Duration:</strong> {getDurationString(execution.started_at, execution.completed_at)}</span>}
          </Typography>
        </Box>
        <Box sx={{ display: 'flex', gap: 1 }}>
          {['excel', 'csv', 'pdf'].map((f) => (
            <Button key={f} size="small" variant="outlined" startIcon={<Download />}
              onClick={() => handleExport(f)} sx={{ fontSize: '0.72rem', textTransform: 'uppercase' }}>
              {f}
            </Button>
          ))}
          {isRunning && (liveStats.waiting || liveStats.waitRemaining > 0) && (
            <Button
              variant="outlined" color="primary" size="small"
              startIcon={skippingWait ? <CircularProgress size={14} /> : <FastForward />}
              onClick={handleSkipWait}
              disabled={skippingWait}
              sx={{ borderColor: '#00B4FF', color: '#00B4FF' }}
            >
              {skippingWait ? 'Skipping...' : 'Skip Wait'}
            </Button>
          )}
          {(isRunning || aborting) && (
            <Button
              variant="outlined" color="error" size="small"
              startIcon={aborting ? <CircularProgress size={14} sx={{ color: '#FF4D6D' }} /> : <Stop />}
              onClick={() => setAbortDialogOpen(true)}
              disabled={aborting}
            >
              {aborting ? 'Aborting...' : 'Abort'}
            </Button>
          )}
          {!isRunning && failed > 0 && (
            <Button
              variant="outlined" color="warning" size="small"
              startIcon={retrying ? <CircularProgress size={14} /> : <Refresh />}
              onClick={handleRetryFailed}
              disabled={retrying}
            >
              {retrying ? 'Starting...' : `Retry Failed (${failed})`}
            </Button>
          )}
          <IconButton size="small" onClick={() => { loadExecution(); loadStepStats(); }} sx={{ color: '#7A8BA8' }}>
            <Refresh fontSize="small" />
          </IconButton>
        </Box>
      </Box>

      {/* Error Alert */}
      {execution.error_message && (
        <Alert
          severity="error"
          icon={<Warning />}
          sx={{ mb: 2, fontFamily: 'JetBrains Mono, monospace', fontSize: '0.8rem' }}
        >
          <strong>Execution Error:</strong> {execution.error_message}
        </Alert>
      )}

      {/* Progress Bar */}
      {(isRunning || progress > 0) && (
        <Box sx={{ mb: 3 }}>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.5 }}>
            <Typography sx={{ fontSize: '0.8rem', color: '#7A8BA8' }}>
              {isRunning ? 'Executing...' : 'Completed'}
            </Typography>
            <Typography sx={{ fontSize: '0.8rem', fontWeight: 700, color: '#00B4FF' }}>
              {completed}/{total} ({progress}%)
            </Typography>
          </Box>
          <LinearProgress variant="determinate" value={Math.min(progress, 100)} sx={{ height: 6, borderRadius: 3 }} />
          {liveStats.hanaPolling && (
            <Alert severity="info" sx={{ mt: 1, fontSize: '0.75rem' }}>
              🔍 Fetching HANA contracts for <strong>{liveStats.hanaCount}</strong> customers
              {liveStats.hanaResolved > 0 && <> ({liveStats.hanaResolved} already resolved)</>}
            </Alert>
          )}
          {liveStats.authToken && (
            <Alert
              severity={liveStats.authToken.status === 'SUCCESS' ? 'success' : 'error'}
              sx={{ mt: 1, fontSize: '0.75rem', fontFamily: 'JetBrains Mono, monospace' }}
            >
              {liveStats.authToken.status === 'SUCCESS'
                ? <>🔑 OAuth token created for <strong>{liveStats.authToken.environment}</strong> ({liveStats.authToken.execution_time_ms}ms)</>
                : <>🔑 OAuth token failed for <strong>{liveStats.authToken.environment}</strong>: {liveStats.authToken.error || liveStats.authToken.message}</>}
            </Alert>
          )}
          {liveStats.phasesSkipped && (
            <Alert severity="warning" sx={{ mt: 1, fontSize: '0.75rem' }}>
              {liveStats.phasesSkipped.reason}
            </Alert>
          )}
          {isRunning && liveStats.waiting && !liveStats.phasesSkipped && (
            <Alert severity="info" sx={{ mt: 1, fontSize: '0.75rem' }}>
              {liveStats.waitRemaining === 0 ? (
                <span>🔄 Wait over — resolving and executing next step...</span>
              ) : (
                <span>⏳ WAIT step — pausing... <strong>{liveStats.waitRemaining ?? liveStats.waitDuration}s</strong> remaining of {liveStats.waitDuration}s before next step...</span>
              )}
            </Alert>
          )}
        </Box>
      )}

      {/* Stats Row */}
      <Card sx={{ mb: 2 }}>
        <CardContent sx={{ py: 2.5 }}>
          <Grid container spacing={2} justifyContent="space-around">
            {reusedCount > 0 ? (
              <>
                <Grid item><StatBox label="Actual API Dispatch" value={total - reusedCount} sub={`Total: ${total}`} color="#E8F0FF" /></Grid>
                <Grid item><StatBox label="New Success" value={success - reusedCount} sub={`Total Success: ${success}`} color="#00D68F" /></Grid>
                <Grid item><StatBox label="Reused (Parent)" value={reusedCount} color="#00B4FF" /></Grid>
              </>
            ) : (
              <>
                <Grid item><StatBox label="Total API Calls" value={total} color="#E8F0FF" /></Grid>
                <Grid item><StatBox label="Success" value={success} color="#00D68F" /></Grid>
              </>
            )}
            <Grid item><StatBox label="Failed" value={failed} color="#FF4D6D" /></Grid>
            <Grid item><StatBox label="Pending" value={Math.max(0, total - completed)} color="#FFAA00" /></Grid>
            <Grid item>
              <StatBox
                label="Avg Response"
                value={liveStats.avg_ms ? `${Math.round(liveStats.avg_ms)}ms` : (execution.avg_response_time_ms ? `${Math.round(execution.avg_response_time_ms)}ms` : '—')}
                color="#4FC3F7"
              />
            </Grid>
            <Grid item>
              <StatBox
                label="Throughput"
                value={liveStats.throughput ? `${liveStats.throughput}/min` : '—'}
                color="#7B2FBE"
              />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {/* Per-operation success breakdown (mini chips) */}
      {stepStats.length > 0 && (
        <Box sx={{ display: 'flex', gap: 1, mb: 2, flexWrap: 'wrap' }}>
          {stepStats.map((s) => (
            <Tooltip key={s.operation} title={`${s.operation}: ${s.success} success, ${s.failed} failed, ${s.skipped} skipped of ${s.total} total`}>
              <Box sx={{
                display: 'flex', alignItems: 'center', gap: 0.5,
                px: 1.5, py: 0.5, borderRadius: '20px',
                border: `1px solid ${OP_COLORS[s.operation] || '#7A8BA8'}40`,
                bgcolor: `${OP_COLORS[s.operation] || '#7A8BA8'}0D`,
                cursor: 'default',
              }}>
                <Typography sx={{ fontSize: '0.68rem', color: OP_COLORS[s.operation] || '#7A8BA8', fontWeight: 700 }}>
                  {s.operation}
                </Typography>
                <Typography sx={{ fontSize: '0.65rem', color: '#00D68F' }}>✅{s.success}</Typography>
                <Typography sx={{ fontSize: '0.65rem', color: '#FF4D6D' }}>❌{s.failed}</Typography>
                {s.skipped > 0 && (
                  <Typography sx={{ fontSize: '0.65rem', color: '#7A8BA8' }}>⏭{s.skipped}</Typography>
                )}
              </Box>
            </Tooltip>
          ))}
        </Box>
      )}

      {/* Tabs */}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: '1px solid rgba(0,180,255,0.1)' }}>
        <Tab label="Live Events" />
        <Tab label={`Logs (${logGroups.length} customers · ${logsTotal} ops)`} />
        <Tab label="Workflow Steps" />
      </Tabs>

      {/* Tab 0: Live Events */}
      {tab === 0 && (
        <Card>
          <Box sx={{
            px: 2, py: 1, borderBottom: '1px solid rgba(0,180,255,0.08)',
            display: 'flex', alignItems: 'center', gap: 1,
          }}>
            <Typography sx={{ fontSize: '0.72rem', color: '#7A8BA8' }}>Order:</Typography>
            <Chip
              label="Newest first"
              size="small"
              clickable
              onClick={() => setEventsOrder('desc')}
              sx={{
                height: 22, fontSize: '0.65rem',
                bgcolor: eventsOrder === 'desc' ? 'rgba(0,180,255,0.18)' : 'transparent',
                color: eventsOrder === 'desc' ? '#00B4FF' : '#7A8BA8',
              }}
            />
            <Chip
              label="Oldest first"
              size="small"
              clickable
              onClick={() => setEventsOrder('asc')}
              sx={{
                height: 22, fontSize: '0.65rem',
                bgcolor: eventsOrder === 'asc' ? 'rgba(0,180,255,0.18)' : 'transparent',
                color: eventsOrder === 'asc' ? '#00B4FF' : '#7A8BA8',
              }}
            />
            {liveStats.lastRetry && (
              <Typography sx={{ fontSize: '0.68rem', color: '#FFAA00', ml: 'auto' }}>
                🔁 Last retry: {liveStats.lastRetry.step_type} {liveStats.lastRetry.customer_uid}
              </Typography>
            )}
          </Box>
          <CardContent sx={{ p: 0, maxHeight: 500, overflow: 'auto' }}>
            {liveEvents.length === 0 ? (
              <Box sx={{ textAlign: 'center', py: 4, color: '#4A5568' }}>
                {isRunning
                  ? <><CircularProgress size={24} sx={{ color: '#00B4FF', mb: 1 }} /><br />Waiting for events...</>
                  : 'No live events. Check the Logs tab for historical data.'
                }
              </Box>
            ) : (
              orderedEvents.map((ev, i) => (
                <LiveEventRow key={ev.id || i} ev={ev} index={i} />
              ))
            )}
            <div ref={eventsEndRef} />
          </CardContent>
        </Card>
      )}

      {/* Tab 1: Logs */}
      {tab === 1 && (
        <Card>
          {/* Operation filter row */}
          <Box sx={{
            px: 2, py: 1.5,
            borderBottom: '1px solid rgba(0,180,255,0.08)',
            display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center',
          }}>
            <Typography sx={{ fontSize: '0.72rem', color: '#7A8BA8', mr: 1 }}>Grouped by customer</Typography>
            <Divider orientation="vertical" flexItem sx={{ mx: 0.5, borderColor: 'rgba(0,180,255,0.15)' }} />
            <Typography sx={{ fontSize: '0.72rem', color: '#7A8BA8', mr: 1 }}>Filter:</Typography>
            <Chip
              label="All"
              size="small"
              clickable
              onClick={() => setLogFilter(null)}
              sx={{
                height: 22, fontSize: '0.65rem',
                bgcolor: logFilter == null ? 'rgba(0,180,255,0.18)' : 'transparent',
                color: logFilter == null ? '#00B4FF' : '#7A8BA8',
                border: '1px solid',
                borderColor: logFilter == null ? '#00B4FF' : 'rgba(0,180,255,0.2)',
              }}
            />
            {allOps.map((op) => {
              const s = stepStats.find((x) => x.operation === op);
              return (
                <Chip
                  key={op}
                  label={`${op} ${s ? `(✅${s.success} ❌${s.failed})` : ''}`}
                  size="small"
                  clickable
                  onClick={() => setLogFilter(op === logFilter ? null : op)}
                  sx={{
                    height: 22, fontSize: '0.6rem',
                    bgcolor: logFilter === op ? `${OP_COLORS[op] || '#7A8BA8'}20` : 'transparent',
                    color: logFilter === op ? (OP_COLORS[op] || '#7A8BA8') : '#7A8BA8',
                    border: '1px solid',
                    borderColor: logFilter === op ? (OP_COLORS[op] || '#7A8BA8') : 'rgba(0,180,255,0.15)',
                  }}
                />
              );
            })}
          </Box>
          <CardContent sx={{ p: 0, maxHeight: 560, overflow: 'auto' }}>
            {filteredGroups.length === 0 ? (
              <Box sx={{ textAlign: 'center', py: 4, color: '#4A5568' }}>No logs yet</Box>
            ) : (
              filteredGroups.map((group, i) => (
                <CustomerLogGroup key={group.customer_uid} group={group} defaultOpen={i < 3} />
              ))
            )}
          </CardContent>
        </Card>
      )}

      {/* Tab 2: Workflow Steps */}
      {tab === 2 && (
        <Card>
          <CardContent sx={{ p: 2.5 }}>
            {(execution.workflow?.steps || []).length === 0 ? (
              <Typography sx={{ color: '#4A5568', textAlign: 'center', py: 4 }}>No steps found</Typography>
            ) : (
              (execution.workflow?.steps || []).map((step, i) => (
                <StepStatRow
                  key={step.id || i}
                  step={step}
                  index={i}
                  stepStats={stepStats}
                  completedSteps={liveStats.completedSteps || {}}
                />
              ))
            )}
          </CardContent>
        </Card>
      )}

      {/* Execution finished dialog */}
      <Dialog open={completionDialogOpen} onClose={() => setCompletionDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{
          color: status === 'COMPLETED' ? '#00D68F' : '#FF4D6D',
          display: 'flex', alignItems: 'center', gap: 1,
        }}>
          {status === 'COMPLETED' ? <CheckCircle /> : <ErrorIcon />}
          Execution {status}
        </DialogTitle>
        <DialogContent>
          <Typography sx={{ color: '#E8F0FF', mb: 2 }}>
            {status === 'COMPLETED'
              ? 'All workflow steps have finished processing.'
              : status === 'ABORTED'
              ? 'Execution was stopped before completion.'
              : 'Execution ended with failures.'}
          </Typography>
          <Box sx={{ display: 'flex', gap: 3, flexWrap: 'wrap', mt: 1 }}>
            {reusedCount > 0 ? (
              <>
                <StatBox label="Actual API Dispatch" value={total - reusedCount} color="#E8F0FF" />
                <StatBox label="New Success" value={success - reusedCount} color="#00D68F" />
                <StatBox label="Reused (Parent)" value={reusedCount} color="#00B4FF" />
                <StatBox label="Failed" value={failed} color="#FF4D6D" />
              </>
            ) : (
              <>
                <StatBox label="Success" value={success} color="#00D68F" />
                <StatBox label="Failed" value={failed} color="#FF4D6D" />
                <StatBox label="Total" value={total} color="#E8F0FF" />
              </>
            )}
          </Box>
          {failed > 0 && status !== 'ABORTED' && (
            <Alert severity="warning" sx={{ mt: 2, fontSize: '0.8rem' }}>
              You can use <strong>Retry Failed</strong> to re-run only the customers that failed or were skipped.
            </Alert>
          )}
        </DialogContent>
        <DialogActions sx={{ p: 2 }}>
          <Button onClick={() => { setCompletionDialogOpen(false); setTab(1); }} sx={{ color: '#7A8BA8' }}>
            View Logs
          </Button>
          <Button variant="contained" onClick={() => setCompletionDialogOpen(false)}>
            OK
          </Button>
        </DialogActions>
      </Dialog>

      {/* Abort Confirmation Dialog */}
      <Dialog open={abortDialogOpen} onClose={() => setAbortDialogOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ color: '#FF4D6D', display: 'flex', alignItems: 'center', gap: 1 }}>
          <Stop /> Abort Execution?
        </DialogTitle>
        <DialogContent>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.9rem' }}>
            This will immediately stop all running API calls and mark the execution as <strong>ABORTED</strong>.
            Already-completed API calls will remain in the logs.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ p: 2 }}>
          <Button onClick={() => setAbortDialogOpen(false)} sx={{ color: '#7A8BA8' }}>Cancel</Button>
          <Button variant="contained" color="error" onClick={handleAbortConfirm} startIcon={<Stop />}>
            Abort Now
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
