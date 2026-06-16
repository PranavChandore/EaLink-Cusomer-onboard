import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, Typography, Button, TextField, Alert,
  CircularProgress, Chip, Divider, Grid, FormControlLabel, Switch,
} from '@mui/material';
import {
  SmartToy, Send, PlayArrow, Edit, Check, ArrowForward,
  Lightbulb, Warning,
} from '@mui/icons-material';
import { aiApi, executionsApi } from '../services/api';
import { useWorkflowStore } from '../store';
import toast from 'react-hot-toast';

const OPERATION_META = {
  ONBOARD:       { color: '#4FC3F7', icon: '👤' },
  WALLET_TOPUP:  { color: '#81C784', icon: '💰' },
  PLAN_PURCHASE: { color: '#FFB74D', icon: '🛒' },
  PLAN_RENEW:    { color: '#CE93D8', icon: '🔄' },
  PLAN_CHANGE:   { color: '#F48FB1', icon: '🔀' },
  PLAN_C_RENEW:  { color: '#80DEEA', icon: '⚡' },
  REVERSAL:      { color: '#EF9A9A', icon: '↩️' },
  WAIT:          { color: '#BCAAA4', icon: '⏳' },
};

const EXAMPLE_COMMANDS = [
  "Onboard 300 customers in QAS and do wallet topup of 50000 then plan purchase and plan renew",
  "Use existing customers and perform plan change for 200 customers",
  "bhai aj QAS madhe 300 plan purchase pahije ani 300 renew kara topup amount should be 500",
  "Create 500 customers, topup 1000000, purchase plan for all then wait 5 minutes and renew",
  "Perform reversal for 100 customers in DEV environment",
];

export default function AICommandPage() {
  const navigate = useNavigate();
  const { loadTemplate } = useWorkflowStore();

  const [command, setCommand] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [launching, setLaunching] = useState(false);
  const [approved, setApproved] = useState(false);
  const [useGemini, setUseGemini] = useState(false);

  const handleParse = async () => {
    if (!command.trim()) { toast.error('Enter a command'); return; }
    setLoading(true);
    setError('');
    setResult(null);
    setApproved(false);
    try {
      const r = await aiApi.parseCommand(command, useGemini);
      setResult(r.data);
    } catch (e) {
      setError(e.response?.data?.detail || 'Failed to parse command');
    } finally {
      setLoading(false);
    }
  };

  const handleLoadInBuilder = () => {
    if (!result?.workflow) return;
    const wfData = result.workflow;
    loadTemplate({
      name: `AI: ${command.slice(0, 40)}`,
      steps: wfData.workflow?.steps || [],
      default_concurrency: wfData.concurrency || 50,
      environment: wfData.environment || 'QAS',
      customer_source: wfData.customer_source,
      count_summary: wfData.count_summary,
    });
    toast.success('Workflow loaded in builder!');
    navigate('/workflow');
  };


  const handleDirectLaunch = async () => {
    if (!result?.workflow || !approved) {
      toast.error('Please review and approve the workflow first');
      return;
    }
    setLaunching(true);
    try {
      const wf = result.workflow;
      const payload = {
        name: `AI: ${command.slice(0, 60)}`,
        environment: wf.environment || 'QAS',
        workflow: wf.workflow || { steps: [] },
        customer_source: wf.customer_source || { source: 'new', count: 10 },
        concurrency: wf.concurrency || 50,
      };
      const r = await executionsApi.create(payload);
      toast.success('Execution launched!');
      navigate(`/execution/${r.data.id}`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Launch failed');
    } finally {
      setLaunching(false);
    }
  };

  return (
    <Box className="animate-fade-in">
      {/* Header */}
      <Box sx={{ mb: 3 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mb: 0.5 }}>
          <Box sx={{
            width: 36, height: 36, borderRadius: '10px',
            background: 'linear-gradient(135deg, #7B2FBE, #00B4FF)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}>
            <SmartToy sx={{ fontSize: 20, color: '#fff' }} />
          </Box>
          <Typography variant="h5" fontWeight={800}>AI Command Mode</Typography>
        </Box>
        <Typography sx={{ color: '#7A8BA8', fontSize: '0.82rem', ml: 6.5 }}>
          Write naturally in any language. Per-step counts work too — e.g. &quot;300 purchase and 200 renew&quot;, &quot;topup amount should be 500&quot;.
        </Typography>
      </Box>

      <Grid container spacing={2.5}>
        {/* Input Panel */}
        <Grid item xs={12} md={7}>
          <Card>
            <CardContent sx={{ p: 3 }}>
              <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', mb: 1.5, fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase' }}>
                Your Command
              </Typography>

              <TextField
                fullWidth multiline rows={4}
                placeholder="Type your workflow command in any language...&#10;Example: 'Onboard 300 customers in QAS and do plan renew'"
                value={command}
                onChange={(e) => setCommand(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter' && e.ctrlKey) handleParse(); }}
                sx={{
                  mb: 2,
                  '& .MuiOutlinedInput-root': {
                    fontFamily: 'Inter, sans-serif',
                    fontSize: '0.9rem',
                  },
                }}
              />

              <Box sx={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 1, mb: 1 }}>
                <Button
                  variant="contained"
                  onClick={handleParse}
                  disabled={loading || !command.trim()}
                  startIcon={loading ? <CircularProgress size={16} sx={{ color: '#fff' }} /> : <SmartToy />}
                >
                  {loading ? 'Parsing...' : 'Parse Command'}
                </Button>
                <FormControlLabel
                  control={
                    <Switch
                      size="small"
                      checked={useGemini}
                      onChange={(e) => setUseGemini(e.target.checked)}
                    />
                  }
                  label={
                    <Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8' }}>
                      Use Gemini AI (paid API)
                    </Typography>
                  }
                />
                <Typography sx={{ fontSize: '0.72rem', color: '#4A5568' }}>
                  Default: free parser · Ctrl+Enter to parse
                </Typography>
              </Box>

              {error && (
                <Alert severity="error" sx={{ mt: 2, fontSize: '0.8rem' }}>{error}</Alert>
              )}
            </CardContent>
          </Card>

          {/* Examples */}
          <Card sx={{ mt: 2 }}>
            <CardContent sx={{ p: 2.5 }}>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.5 }}>
                <Lightbulb sx={{ fontSize: 16, color: '#FFAA00' }} />
                <Typography sx={{ fontSize: '0.75rem', color: '#FFAA00', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                  Example Commands
                </Typography>
              </Box>
              {EXAMPLE_COMMANDS.map((ex, i) => (
                <Box
                  key={i}
                  onClick={() => setCommand(ex)}
                  sx={{
                    p: 1.2, mb: 0.8, borderRadius: '8px', cursor: 'pointer',
                    border: '1px solid rgba(0,180,255,0.08)',
                    fontSize: '0.8rem', color: '#7A8BA8',
                    '&:hover': { bgcolor: 'rgba(0,180,255,0.05)', borderColor: 'rgba(0,180,255,0.25)', color: '#E8F0FF' },
                    transition: 'all 0.15s',
                    fontStyle: 'italic',
                  }}
                >
                  "{ex}"
                </Box>
              ))}
            </CardContent>
          </Card>
        </Grid>

        {/* Parsed Result */}
        <Grid item xs={12} md={5}>
          {result ? (
            <Card sx={{ border: '1px solid rgba(0,180,255,0.2)', bgcolor: 'rgba(0,180,255,0.04)' }}>
              <CardContent sx={{ p: 2.5 }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
                  <Check sx={{ color: '#00D68F', fontSize: 18 }} />
                  <Typography sx={{ fontWeight: 700, color: '#00D68F', fontSize: '0.85rem' }}>
                    Workflow Parsed
                  </Typography>
                </Box>

                <Alert severity="warning" sx={{ mb: 2, fontSize: '0.75rem' }} icon={<Warning fontSize="small" />}>
                  Review the workflow carefully before executing.
                  {result.parser_mode === 'gemini'
                    ? ' Parsed with Gemini (API usage applies).'
                    : ' Parsed with free NL parser.'}
                </Alert>

                {(result.warnings?.length > 0) && (
                  <Alert severity="info" sx={{ mb: 1.5, fontSize: '0.75rem' }}>
                    {result.warnings.map((w, i) => <div key={i}>{w}</div>)}
                  </Alert>
                )}
                {(result.suggestions?.length > 0) && (
                  <Alert severity="info" icon={<Lightbulb fontSize="small" />} sx={{ mb: 1.5, fontSize: '0.75rem' }}>
                    <strong>Suggestions:</strong>
                    {result.suggestions.map((s, i) => <div key={i}>{s}</div>)}
                  </Alert>
                )}

                {/* Explanation */}
                <Typography sx={{ fontSize: '0.8rem', color: '#7A8BA8', mb: 2, fontStyle: 'italic' }}>
                  {result.explanation}
                </Typography>

                {/* Environment + Source */}
                <Box sx={{ display: 'flex', gap: 1, mb: 2, flexWrap: 'wrap' }}>
                  <Chip label={result.workflow?.environment || 'QAS'} size="small" sx={{
                    bgcolor: result.workflow?.environment === 'DEV' ? 'rgba(79,195,247,0.12)' : 'rgba(0,214,143,0.12)',
                    color: result.workflow?.environment === 'DEV' ? '#4FC3F7' : '#00D68F',
                    fontWeight: 700, fontSize: '0.7rem',
                  }} />
                  <Chip
                    label={`${result.workflow?.customer_source?.source || 'new'} customers`}
                    size="small"
                    sx={{ bgcolor: 'rgba(0,180,255,0.1)', color: '#00B4FF', fontWeight: 700, fontSize: '0.7rem' }}
                  />
                  <Chip
                    label={`pool: ${result.workflow?.customer_source?.count ?? result.workflow?.count_summary?.pool_count ?? '?'}`}
                    size="small"
                    sx={{ bgcolor: 'rgba(123,47,190,0.12)', color: '#7B2FBE', fontWeight: 700, fontSize: '0.7rem' }}
                  />
                </Box>

                {result.workflow?.count_summary?.reason && (
                  <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', mb: 1.5, fontStyle: 'italic' }}>
                    {result.workflow.count_summary.reason}
                  </Typography>
                )}

                {/* Workflow steps */}
                <Typography sx={{ fontSize: '0.7rem', color: '#4A5568', textTransform: 'uppercase', letterSpacing: '0.08em', mb: 1, fontWeight: 600 }}>
                  Generated Workflow
                </Typography>
                <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 0.3, mb: 2.5 }}>
                  {(result.workflow?.workflow?.steps || []).map((step, i) => {
                    const meta = OPERATION_META[step.type] || { color: '#7A8BA8', icon: '●' };
                    let val;
                    if (step.type === 'WAIT') {
                      val = `${Math.floor((step.duration_seconds || 300) / 60)}min`;
                    } else if (step.type === 'WALLET_TOPUP' && step.count != null && step.amount != null) {
                      const mode = step.payload_overrides?.paymentMode;
                      val = `${step.count} × ${step.amount.toLocaleString()} IQD${mode ? ` (${mode})` : ''}`;
                    } else if (step.amount) {
                      val = step.amount.toLocaleString();
                    } else {
                      val = step.count;
                    }
                    return (
                      <Box key={step.id || i} sx={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start' }}>
                        <Box sx={{
                          px: 2, py: 0.7, borderRadius: '16px',
                          border: `1px solid ${meta.color}40`,
                          bgcolor: `${meta.color}10`,
                          display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap',
                        }}>
                          <span style={{ fontSize: 13 }}>{meta.icon}</span>
                          <Typography sx={{ fontSize: '0.8rem', fontWeight: 700, color: meta.color }}>
                            {step.type}{val ? `(${val})` : ''}
                          </Typography>
                          {step.payload_overrides?.planOperation?.[0]?.commitPeriodValue != null && (
                            <Chip
                              label={`${step.payload_overrides.planOperation[0].commitPeriodValue}mo commit`}
                              size="small"
                              sx={{ height: 18, fontSize: '0.6rem' }}
                            />
                          )}
                        </Box>
                        {i < (result.workflow?.workflow?.steps?.length - 1) && (
                          <Box sx={{ width: 1, height: 8, bgcolor: 'rgba(0,180,255,0.2)', ml: 3.5, my: 0.2 }} />
                        )}
                      </Box>
                    );
                  })}
                </Box>

                <Divider sx={{ mb: 2, borderColor: 'rgba(0,180,255,0.1)' }} />

                {/* Approve toggle */}
                <Box
                  onClick={() => setApproved(!approved)}
                  sx={{
                    display: 'flex', alignItems: 'center', gap: 1.5, p: 1.5,
                    borderRadius: '10px', cursor: 'pointer', mb: 2,
                    border: `1px solid ${approved ? '#00D68F40' : 'rgba(0,180,255,0.15)'}`,
                    bgcolor: approved ? 'rgba(0,214,143,0.06)' : 'transparent',
                    transition: 'all 0.2s',
                  }}
                >
                  <Box sx={{
                    width: 20, height: 20, borderRadius: '50%',
                    border: `2px solid ${approved ? '#00D68F' : '#7A8BA8'}`,
                    bgcolor: approved ? '#00D68F' : 'transparent',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    flexShrink: 0,
                  }}>
                    {approved && <Check sx={{ fontSize: 12, color: '#080C14' }} />}
                  </Box>
                  <Typography sx={{ fontSize: '0.8rem', fontWeight: 600, color: approved ? '#00D68F' : '#7A8BA8' }}>
                    I have reviewed and approve this workflow
                  </Typography>
                </Box>

                {/* Action buttons */}
                <Button
                  fullWidth variant="contained"
                  startIcon={launching ? <CircularProgress size={16} sx={{ color: '#fff' }} /> : <PlayArrow />}
                  onClick={handleDirectLaunch}
                  disabled={!approved || launching}
                  sx={{ mb: 1, py: 1.1 }}
                >
                  Launch Execution
                </Button>
                <Button
                  fullWidth variant="outlined"
                  startIcon={<Edit />}
                  onClick={handleLoadInBuilder}
                  sx={{ fontSize: '0.82rem' }}
                >
                  Edit in Workflow Builder
                </Button>
              </CardContent>
            </Card>
          ) : (
            <Box sx={{
              height: 300, display: 'flex', flexDirection: 'column',
              alignItems: 'center', justifyContent: 'center',
              border: '2px dashed rgba(0,180,255,0.1)', borderRadius: '16px',
              color: '#4A5568',
            }}>
              <SmartToy sx={{ fontSize: 48, mb: 2, color: '#7B2FBE', opacity: 0.5 }} />
              <Typography sx={{ fontWeight: 600, mb: 0.5 }}>AI Workflow Parser</Typography>
              <Typography sx={{ fontSize: '0.8rem', textAlign: 'center', maxWidth: 260 }}>
                Type a command and click Parse. The AI will generate a workflow for your review.
              </Typography>
            </Box>
          )}
        </Grid>
      </Grid>
    </Box>
  );
}
