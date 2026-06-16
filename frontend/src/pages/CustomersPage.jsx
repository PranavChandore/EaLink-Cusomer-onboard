import { useEffect, useState, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, Typography, Button, Chip, Tooltip, IconButton,
  TextField, FormControl, InputLabel, Select, MenuItem, Grid,
  Dialog, DialogTitle, DialogContent, DialogActions,
  Alert, Divider, Slider, Switch, FormControlLabel, CircularProgress,
  Stepper, Step, StepLabel, Badge, Paper,
} from '@mui/material';
import {
  AgGridReact,
} from 'ag-grid-react';
import 'ag-grid-community/styles/ag-grid.css';
import 'ag-grid-community/styles/ag-theme-alpine.css';
import {
  Download, Refresh, Upload, FlashOn, Close, CheckCircle,
  Person, AccountBalanceWallet, ShoppingCart, Autorenew,
  CompareArrows, Loop, Undo, Info, Warning,
} from '@mui/icons-material';
import Editor from '@monaco-editor/react';
import { customersApi, executionsApi } from '../services/api';
import { format } from 'date-fns';
import toast from 'react-hot-toast';

// ─── Constants ────────────────────────────────────────────────────────────────

const STATUS_COLORS = { ACTIVE: '#00D68F', PENDING: '#FFAA00', FAILED: '#FF4D6D' };
const ENV_COLORS    = { DEV: '#4FC3F7', QAS: '#00D68F', PROD: '#FF4D6D' };

const OPERATIONS = [
  { type: 'ONBOARD',       label: 'Onboard',          icon: <Person />,              color: '#4FC3F7', needsContract: false, needsActual: false },
  { type: 'WALLET_TOPUP',  label: 'Wallet Top-Up',    icon: <AccountBalanceWallet />, color: '#81C784', needsContract: false, needsActual: false },
  { type: 'PLAN_PURCHASE', label: 'Plan Purchase',     icon: <ShoppingCart />,        color: '#FFB74D', needsContract: true,  needsActual: false },
  { type: 'PLAN_RENEW',    label: 'Plan Renew',        icon: <Autorenew />,           color: '#CE93D8', needsContract: true,  needsActual: true  },
  { type: 'PLAN_CHANGE',   label: 'Plan Change',       icon: <CompareArrows />,       color: '#F48FB1', needsContract: true,  needsActual: true  },
  { type: 'PLAN_C_RENEW',  label: 'Change + Renew',    icon: <Loop />,                color: '#80DEEA', needsContract: true,  needsActual: true  },
  { type: 'REVERSAL',      label: 'Reversal',          icon: <Undo />,                color: '#EF9A9A', needsContract: true,  needsActual: true  },
];

const PLAN_TYPES = ['FIBER 75', 'FIBER 150', 'FIBER 300', 'FIBER 500', 'FIBER 1000'];

const DEFAULT_TEMPLATES = {
  ONBOARD: {
    firstName: "USER{{uid}}",
    streetAddress1: "Street {{uid}}",
    city: "BG",
    region: "SOUTH",
    country: "IQ",
    mobile: ["077{{uid}}"],
    emailID: ["user{{uid}}@gmail.com"],
    BPKind: "Z003",
    partnerNumber: "{{uid}}",
    ERPLegacyID: "{{uid}}",
    nationalIDNumber: "{{uid}}",
    salutation: "MR",
    lastName: "",
    district: "Baiji",
    postalCode: 410300,
    telephone: ["077{{uid}}"],
    distrChannel: 10,
    LOB: [
      {
        companyCode: 1000,
        division: 10,
        currency: "IQD",
        advancePurchaseFlag: "A",
        creditLimit: 1000,
        invoicingCategory: 1,
        payTerm: 5
      }
    ]
  },
  WALLET_TOPUP: {
    bussinessPartnerID: "{{uid}}",
    amount: 60000,
    LOB: 10,
    companyCode: "1000",
    currency: "IQD",
    paymentMode: "CASH",
    transactionDetail: {
      transactionID: "{{tx_id}}",
      transactionUser: "CM",
      transactionTimestamp: "{{timestamp}}"
    }
  },
  PLAN_PURCHASE: {
    planOperation: [
      {
        commitPeriodUOM: "M",
        aaaUsername: "USER{{uid}}",
        endUserId: "{{uid}}",
        operation: "N",
        commitPeriodValue: 1,
        items: [
          {
            id: "BASE_PLAN",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 75"}]}]
          },
          {
            id: "IPTV",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 75"}]}]
          },
          {
            id: "PARENTAL_CONTROL",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 75"}]}]
          }
        ],
        quantity: 1,
        purchaseType: "B",
        salesType: "O",
        serviceType: "PREPAID",
        bundleCode: "FTTH_BASIC",
        zoneId: "FDT26-RBG69",
        newCustomer: true,
        welcomeValidity: 0,
        distributionChannel: "10",
        salesOrg: 1000,
        LOB: 10,
        customerLifecycleStatus: "A",
        transactionDetail: {"transactionUser": "CM"},
        aaaPassword: "1122",
        PIN: null,
        paymentMode: "EW",
        paymentMethod: "W",
        ccTransactionId: null,
        validationAmount: 5000.0,
        contractId: "{{contract_id}}"
      }
    ],
    transactionDetail: {"transactionUser": "CM"}
  },
  PLAN_RENEW: {
    planOperation: [
      {
        operation: "R",
        endUserId: "{{uid}}",
        aaaUsername: "USER{{uid}}",
        aaaPassword: "1122",
        zoneId: "FDT26-RBG69",
        paymentMode: "EW",
        welcomeValidity: 0,
        commitPeriodUOM: "M",
        commitPeriodValue: "1",
        serviceType: "PREPAID",
        purchaseType: "B",
        contractId: "{{contract_id}}",
        paymentMethod: "W",
        PIN: "",
        quantity: 1,
        LOB: 10,
        bundleCode: "FTTH_BASIC",
        salesOrg: 1000,
        validationAmount: 0,
        distributionChannel: "10",
        customerLifecycleStatus: "A",
        items: [
          {
            id: "BASE_PLAN",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          },
          {
            id: "IPTV",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          },
          {
            id: "PARENTAL_CONTROL",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          }
        ]
      }
    ]
  },
  PLAN_CHANGE: {
    planOperation: [
      {
        operation: "C",
        endUserId: "{{uid}}",
        aaaUsername: "USER{{uid}}",
        aaaPassword: "1122",
        zoneId: "FDT26-RBG69",
        paymentMode: "EW",
        welcomeValidity: 0,
        commitPeriodUOM: "M",
        commitPeriodValue: "1",
        serviceType: "PREPAID",
        purchaseType: "B",
        contractId: "{{contract_id}}",
        paymentMethod: "W",
        PIN: "",
        quantity: 1,
        LOB: 10,
        bundleCode: "FTTH_BASIC",
        salesOrg: 1000,
        validationAmount: 0,
        distributionChannel: "10",
        customerLifecycleStatus: "A",
        items: [
          {
            id: "BASE_PLAN",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          },
          {
            id: "IPTV",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          },
          {
            id: "PARENTAL_CONTROL",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          }
        ]
      }
    ]
  },
  PLAN_C_RENEW: {
    planOperation: [
      {
        operation: "CR",
        endUserId: "{{uid}}",
        aaaUsername: "USER{{uid}}",
        aaaPassword: "1122",
        zoneId: "FDT26-RBG69",
        paymentMode: "EW",
        welcomeValidity: 0,
        commitPeriodUOM: "M",
        commitPeriodValue: "1",
        serviceType: "PREPAID",
        purchaseType: "B",
        contractId: "{{contract_id}}",
        paymentMethod: "W",
        PIN: "",
        quantity: 1,
        LOB: 10,
        bundleCode: "FTTH_BASIC",
        salesOrg: 1000,
        validationAmount: 0,
        distributionChannel: "10",
        customerLifecycleStatus: "A",
        items: [
          {
            id: "BASE_PLAN",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          },
          {
            id: "IPTV",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          },
          {
            id: "PARENTAL_CONTROL",
            characteristic: [{"name": "PLAN_TYPE", "value": [{"value": "FIBER 150"}]}]
          }
        ]
      }
    ]
  },
  REVERSAL: {
    planOperation: [
      {
        operation: "REV",
        endUserId: "{{uid}}",
        aaaUsername: "USER{{uid}}",
        contractId: "{{contract_id}}",
        LOB: 10,
        transactionDetail: { transactionUser: "CM" }
      }
    ]
  }
};

// ─── Cell Renderers ───────────────────────────────────────────────────────────

const StatusCell = (p) => {
  const c = STATUS_COLORS[p.value] || '#7A8BA8';
  return (
    <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, px: 1, py: 0.2, borderRadius: '12px', bgcolor: `${c}18`, color: c, fontSize: '0.7rem', fontWeight: 700 }}>
      <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: c }} />
      {p.value}
    </Box>
  );
};

const EnvCell = (p) => {
  const c = ENV_COLORS[p.value] || '#7A8BA8';
  return <Box sx={{ display: 'inline-flex', px: 1, py: 0.2, borderRadius: '12px', bgcolor: `${c}18`, color: c, fontSize: '0.7rem', fontWeight: 700 }}>{p.value}</Box>;
};

const MonoCell = (p) => (
  <span
    style={{
      fontFamily: 'JetBrains Mono, monospace',
      fontSize: '11px',
      color: p.value ? '#81C784' : '#4A5568',
      userSelect: 'text',
      cursor: 'text',
    }}
  >
    {p.value || '—'}
  </span>
);

// ─── Customer Journey Cell ────────────────────────────────────────────────────
const JOURNEY_STEPS = [
  { key: 'ONBOARD_STATUS',       label: 'ONB',    color: '#4FC3F7' },
  { key: 'TOPUP_STATUS',         label: 'TOPUP',  color: '#81C784' },
  { key: 'WALLET_TOPUP_STATUS',  label: 'TOPUP',  color: '#81C784' },
  { key: 'PLAN_PURCHASE_STATUS', label: 'PURCH',  color: '#FFB74D' },
  { key: 'PLAN_RENEW_STATUS',    label: 'RENEW',  color: '#CE93D8' },
  { key: 'PLAN_CHANGE_STATUS',   label: 'CHG',    color: '#F48FB1' },
  { key: 'PLAN_C_RENEW_STATUS',  label: 'C+R',    color: '#80DEEA' },
  { key: 'REVERSAL_STATUS',      label: 'REV',    color: '#EF9A9A' },
];

const CustomerJourneyCell = (p) => {
  const results = p.data?.step_results || {};
  // Deduplicate: TOPUP_STATUS and WALLET_TOPUP_STATUS are the same op
  const seen = new Set();
  const chips = [];
  for (const step of JOURNEY_STEPS) {
    const status = results[step.key];
    if (!status) continue;
    const uniqLabel = step.label;
    if (seen.has(uniqLabel)) continue;
    seen.add(uniqLabel);
    const statusColor =
      status === 'SUCCESS' ? step.color
      : status === 'FAILED' ? '#FF4D6D'
      : status === 'SKIPPED' ? '#4A5568'
      : '#FFAA00';
    chips.push(
      <Box
        key={step.key}
        sx={{
          display: 'inline-flex', alignItems: 'center', gap: 0.3,
          px: 0.8, py: 0.1, borderRadius: '6px', mr: 0.4,
          bgcolor: `${statusColor}18`, border: `1px solid ${statusColor}40`,
          fontSize: '0.6rem', fontWeight: 700, color: statusColor,
          whiteSpace: 'nowrap', flexShrink: 0,
        }}
      >
        {status === 'SUCCESS' ? '✓' : status === 'FAILED' ? '✗' : status === 'SKIPPED' ? '⏭' : '?'}
        {' '}{uniqLabel}
      </Box>
    );
  }
  if (chips.length === 0) {
    return <span style={{ color: '#4A5568', fontSize: '11px' }}>—</span>;
  }
  return <Box sx={{ display: 'flex', alignItems: 'center', flexWrap: 'nowrap', overflow: 'hidden' }}>{chips}</Box>;
};

// ─── Quick Operation Dialog ───────────────────────────────────────────────────

function QuickOperationDialog({ open, onClose, selectedCustomers, onLaunched }) {
  const navigate = useNavigate();
  const [operation, setOperation] = useState(null);
  const [amount, setAmount]       = useState(10000);
  const [paymentMode, setPaymentMode] = useState('CASH');
  const [planType, setPlanType]   = useState('FIBER 150');
  const [txUser, setTxUser]       = useState('CM');
  const [concurrency, setConcurrency] = useState(10);
  const [useHana, setUseHana]     = useState(true);
  const [launching, setLaunching] = useState(false);

  // Payload customization states
  const [useFullPayload, setUseFullPayload] = useState(false);
  const [payloadOverridesJson, setPayloadOverridesJson] = useState('{}');
  const [fullPayloadJson, setFullPayloadJson] = useState('');

  // Reset states when dialog opens
  useEffect(() => {
    if (open) {
      setOperation(null);
      setAmount(10000);
      setPaymentMode('CASH');
      setPlanType('FIBER 150');
      setTxUser('CM');
      setConcurrency(10);
      setUseHana(true);
      setUseFullPayload(false);
      setPayloadOverridesJson('{}');
      setFullPayloadJson('');
    }
  }, [open]);

  // Pre-populate template when operation changes
  useEffect(() => {
    if (operation) {
      const template = DEFAULT_TEMPLATES[operation];
      setFullPayloadJson(template ? JSON.stringify(template, null, 2) : '{}');
      setPayloadOverridesJson('{}');
    }
  }, [operation]);

  // Detect environment from first selected customer
  const env = selectedCustomers[0]?.environment || 'QAS';

  // Analyse readiness of selected customers for chosen operation
  const opMeta = OPERATIONS.find(o => o.type === operation);
  const missingContract = opMeta?.needsContract
    ? selectedCustomers.filter(c => !c.contract_id && !c.actual_contract_id).length
    : 0;
  const missingActual = opMeta?.needsActual
    ? selectedCustomers.filter(c => !c.actual_contract_id).length
    : 0;
  const allHaveActual = missingActual === 0;

  const handleReset = () => { setOperation(null); };

  const handleLaunch = async () => {
    if (!operation) { toast.error('Select an operation first'); return; }
    setLaunching(true);
    try {
      const stepConfig = { type: operation, id: `quick-${Date.now()}` };

      if (useFullPayload) {
        stepConfig.use_full_payload = true;
        try {
          stepConfig.full_payload_template = JSON.parse(fullPayloadJson);
        } catch {
          toast.error('Invalid template JSON structure');
          setLaunching(false);
          return;
        }
      } else {
        stepConfig.use_full_payload = false;
        if (operation === 'WALLET_TOPUP') {
          stepConfig.amount = amount;
        }
        if (['PLAN_PURCHASE', 'PLAN_RENEW', 'PLAN_CHANGE', 'PLAN_C_RENEW'].includes(operation)) {
          stepConfig.plan_type = planType;
        }
        if (operation === 'PLAN_PURCHASE') {
          stepConfig.transaction_user = txUser;
        }
        if (['PLAN_RENEW', 'PLAN_CHANGE', 'PLAN_C_RENEW'].includes(operation)) {
          stepConfig.use_hana_contract = useHana && !allHaveActual;
        }

        // Parse and merge overrides
        try {
          const overrides = JSON.parse(payloadOverridesJson);
          const finalOverrides = { ...overrides };
          if (operation === 'WALLET_TOPUP' && !finalOverrides.paymentMode) {
            finalOverrides.paymentMode = paymentMode;
          }
          stepConfig.payload_overrides = finalOverrides;
        } catch {
          toast.error('Invalid overrides JSON structure');
          setLaunching(false);
          return;
        }
      }

      const uids = selectedCustomers.map(c => c.uid);
      const payload = {
        name: `Quick ${opMeta?.label || operation} — ${uids.length} customers`,
        environment: env,
        concurrency,
        customer_source: { source: 'selected', uids },
        workflow: {
          name: `Quick ${operation}`,
          steps: [stepConfig],
        },
      };

      const r = await executionsApi.create(payload);
      toast.success(`🚀 Launched! Execution ID: ${r.data.id.slice(0, 8)}...`);
      onLaunched?.();
      onClose();
      navigate(`/execution/${r.data.id}`);
    } catch (e) {
      toast.error(e?.response?.data?.detail || 'Launch failed');
    } finally {
      setLaunching(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth
      PaperProps={{ sx: { bgcolor: '#0D1B2E', border: '1px solid rgba(0,180,255,0.18)', borderRadius: '16px' } }}>
      <DialogTitle sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', pb: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
          <FlashOn sx={{ color: '#00B4FF' }} />
          <Typography fontWeight={800}>Quick Operation</Typography>
          <Chip
            label={`${selectedCustomers.length} customers · ${env}`}
            size="small"
            sx={{ bgcolor: `${ENV_COLORS[env] || '#7A8BA8'}18`, color: ENV_COLORS[env] || '#7A8BA8', fontWeight: 700 }}
          />
        </Box>
        <IconButton onClick={onClose} size="small" sx={{ color: '#7A8BA8' }}><Close fontSize="small" /></IconButton>
      </DialogTitle>

      <DialogContent sx={{ pt: 1 }}>
        {/* Step 1: Pick Operation */}
        <Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8', mb: 1.5, fontWeight: 600 }}>
          Select Operation
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mb: 3 }}>
          {OPERATIONS.map(op => (
            <Box
              key={op.type}
              onClick={() => setOperation(op.type)}
              sx={{
                display: 'flex', alignItems: 'center', gap: 1,
                px: 2, py: 1.2, borderRadius: '12px', cursor: 'pointer',
                border: '1px solid',
                borderColor: operation === op.type ? op.color : 'rgba(0,180,255,0.15)',
                bgcolor: operation === op.type ? `${op.color}18` : 'rgba(0,0,0,0.2)',
                transition: 'all 0.15s',
                '&:hover': { borderColor: op.color, bgcolor: `${op.color}12` },
              }}
            >
              <Box sx={{ color: op.color, display: 'flex', fontSize: 18 }}>{op.icon}</Box>
              <Typography sx={{ fontSize: '0.8rem', fontWeight: operation === op.type ? 700 : 400, color: operation === op.type ? op.color : '#E8F0FF' }}>
                {op.label}
              </Typography>
              {operation === op.type && <CheckCircle sx={{ color: op.color, fontSize: 16, ml: 0.5 }} />}
            </Box>
          ))}
        </Box>

        {/* Step 2: Operation Parameters */}
        {operation && (
          <>
            <Divider sx={{ mb: 2, borderColor: 'rgba(0,180,255,0.1)' }} />
            
            {/* Payload Mode Selector */}
            <Box sx={{ display: 'flex', justifyContent: 'center', mb: 2.5 }}>
              <Box sx={{ display: 'flex', bgcolor: 'rgba(0,0,0,0.3)', borderRadius: '20px', p: 0.5, border: '1px solid rgba(0,180,255,0.12)' }}>
                <Button
                  size="small"
                  onClick={() => setUseFullPayload(false)}
                  sx={{
                    fontSize: '0.75rem', py: 0.5, px: 2.5, borderRadius: '16px',
                    textTransform: 'none',
                    bgcolor: !useFullPayload ? 'rgba(0,180,255,0.2)' : 'transparent',
                    color: !useFullPayload ? '#00B4FF' : '#7A8BA8',
                    fontWeight: 700,
                    '&:hover': { bgcolor: !useFullPayload ? 'rgba(0,180,255,0.3)' : 'rgba(255,255,255,0.05)' }
                  }}
                >
                  Form Fields
                </Button>
                <Button
                  size="small"
                  onClick={() => setUseFullPayload(true)}
                  sx={{
                    fontSize: '0.75rem', py: 0.5, px: 2.5, borderRadius: '16px',
                    textTransform: 'none',
                    bgcolor: useFullPayload ? 'rgba(0,180,255,0.2)' : 'transparent',
                    color: useFullPayload ? '#00B4FF' : '#7A8BA8',
                    fontWeight: 700,
                    '&:hover': { bgcolor: useFullPayload ? 'rgba(0,180,255,0.3)' : 'rgba(255,255,255,0.05)' }
                  }}
                >
                  Full Payload JSON
                </Button>
              </Box>
            </Box>

            <Grid container spacing={2}>
              {!useFullPayload && (
                <>
                  {/* WALLET_TOPUP params */}
                  {operation === 'WALLET_TOPUP' && (
                    <>
                      <Grid item xs={6}>
                        <TextField label="Amount (IQD)" type="number" value={amount}
                          onChange={e => setAmount(Number(e.target.value))} size="small" fullWidth />
                      </Grid>
                      <Grid item xs={6}>
                        <FormControl size="small" fullWidth>
                          <InputLabel>Payment Mode</InputLabel>
                          <Select value={paymentMode} label="Payment Mode" onChange={e => setPaymentMode(e.target.value)}>
                            {['CASH', 'EW', 'CC'].map(m => <MenuItem key={m} value={m}>{m}</MenuItem>)}
                          </Select>
                        </FormControl>
                      </Grid>
                    </>
                  )}

                  {/* Plan operation params */}
                  {['PLAN_PURCHASE', 'PLAN_RENEW', 'PLAN_CHANGE', 'PLAN_C_RENEW'].includes(operation) && (
                    <Grid item xs={6}>
                      <FormControl size="small" fullWidth>
                        <InputLabel>Plan Type</InputLabel>
                        <Select value={planType} label="Plan Type" onChange={e => setPlanType(e.target.value)}>
                          {PLAN_TYPES.map(t => <MenuItem key={t} value={t}>{t}</MenuItem>)}
                        </Select>
                      </FormControl>
                    </Grid>
                  )}

                  {operation === 'PLAN_PURCHASE' && (
                    <Grid item xs={6}>
                      <TextField label="Transaction User" value={txUser}
                        onChange={e => setTxUser(e.target.value)} size="small" fullWidth />
                    </Grid>
                  )}

                  {['PLAN_RENEW', 'PLAN_CHANGE', 'PLAN_C_RENEW'].includes(operation) && (
                    <Grid item xs={12}>
                      <FormControlLabel
                        control={<Switch checked={useHana && !allHaveActual} onChange={e => setUseHana(e.target.checked)} size="small" disabled={allHaveActual} />}
                        label={
                          <Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8' }}>
                            {allHaveActual
                              ? '✅ All customers have actual_contract_id — HANA lookup skipped'
                              : `Fetch actual contract from HANA for ${missingActual} customers without it`}
                          </Typography>
                        }
                      />
                    </Grid>
                  )}
                </>
              )}

              <Grid item xs={6}>
                <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', mb: 0.5 }}>
                  Concurrency: {concurrency}
                </Typography>
                <Slider value={concurrency} onChange={(_, v) => setConcurrency(v)}
                  min={1} max={50} step={1} sx={{ color: opMeta?.color || '#00B4FF' }} />
              </Grid>
            </Grid>

            {/* Custom editors below standard params */}
            {!useFullPayload && (
              <Box sx={{ mt: 2 }}>
                <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', mb: 1, fontWeight: 600 }}>
                  Payload Overrides (JSON format, merged on top of standard fields)
                </Typography>
                <Box sx={{ borderRadius: '8px', overflow: 'hidden', border: '1px solid rgba(0,180,255,0.15)' }}>
                  <Editor
                    height="120px"
                    language="json"
                    value={payloadOverridesJson}
                    onChange={setPayloadOverridesJson}
                    theme="vs-dark"
                    options={{ minimap: { enabled: false }, fontSize: 12, lineNumbers: 'off', scrollBeyondLastLine: false }}
                  />
                </Box>
              </Box>
            )}

            {useFullPayload && (
              <Box sx={{ mt: 2 }}>
                <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', mb: 1, fontWeight: 600 }}>
                  Full Payload Template JSON (supports placeholders)
                </Typography>
                <Box sx={{ borderRadius: '8px', overflow: 'hidden', border: '1px solid rgba(0,180,255,0.15)' }}>
                  <Editor
                    height="200px"
                    language="json"
                    value={fullPayloadJson}
                    onChange={setFullPayloadJson}
                    theme="vs-dark"
                    options={{ minimap: { enabled: false }, fontSize: 12, lineNumbers: 'on', scrollBeyondLastLine: false }}
                  />
                </Box>
                <Typography sx={{ fontSize: '0.68rem', color: '#7A8BA8', mt: 0.5 }}>
                  Placeholders: <code>{"{{uid}}"}</code>, <code>{"{{contract_id}}"}</code>, <code>{"{{tx_id}}"}</code>, <code>{"{{timestamp}}"}</code>
                </Typography>
              </Box>
            )}

            {/* Readiness Warnings */}
            {missingContract > 0 && (
              <Alert severity="warning" icon={<Warning />} sx={{ mt: 2, fontSize: '0.78rem' }}>
                <strong>{missingContract} customers</strong> have no contract_id.
                {opMeta?.needsActual
                  ? ' Their PLAN_RENEW/CHANGE requests will be SKIPPED unless HANA lookup resolves a contract.'
                  : ' Their plan purchase may fail.'}
              </Alert>
            )}
            {opMeta?.needsActual && !allHaveActual && (
              <Alert severity="info" icon={<Info />} sx={{ mt: 1, fontSize: '0.78rem' }}>
                <strong>{missingActual} customers</strong> missing actual_contract_id.
                {useHana
                  ? ' HANA lookup will be performed before execution (+45s replication wait).'
                  : ' Enable "Fetch from HANA" above or these will be SKIPPED.'}
              </Alert>
            )}
          </>
        )}

        {/* Step 3: Customer Preview */}
        {operation && (
          <>
            <Divider sx={{ my: 2, borderColor: 'rgba(0,180,255,0.1)' }} />
            <Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8', mb: 1, fontWeight: 600 }}>
              Selected Customers ({selectedCustomers.length})
            </Typography>
            <Box sx={{ maxHeight: 200, overflow: 'auto', borderRadius: '8px', border: '1px solid rgba(0,180,255,0.1)' }}>
              {selectedCustomers.slice(0, 50).map((c, i) => (
                <Box key={c.uid} sx={{
                  display: 'flex', gap: 2, alignItems: 'center', px: 2, py: 1,
                  borderBottom: i < selectedCustomers.length - 1 ? '1px solid rgba(0,180,255,0.05)' : 'none',
                  '&:hover': { bgcolor: 'rgba(0,180,255,0.03)' },
                }}>
                  <Typography sx={{ fontFamily: 'JetBrains Mono, monospace', fontSize: '0.72rem', color: '#E8F0FF', width: 100, flexShrink: 0 }}>
                    {c.uid}
                  </Typography>
                  {c.contract_id ? (
                    <Chip label="contract ✓" size="small" sx={{ height: 18, fontSize: '0.6rem', bgcolor: 'rgba(0,214,143,0.1)', color: '#00D68F' }} />
                  ) : (
                    <Chip label="no contract" size="small" sx={{ height: 18, fontSize: '0.6rem', bgcolor: 'rgba(255,170,0,0.1)', color: '#FFAA00' }} />
                  )}
                  {c.actual_contract_id ? (
                    <Chip label="actual ✓" size="small" sx={{ height: 18, fontSize: '0.6rem', bgcolor: 'rgba(0,214,143,0.1)', color: '#00D68F' }} />
                  ) : opMeta?.needsActual ? (
                    <Chip label="actual missing" size="small" sx={{ height: 18, fontSize: '0.6rem', bgcolor: 'rgba(255,77,109,0.1)', color: '#FF4D6D' }} />
                  ) : null}
                  <Typography sx={{ fontFamily: 'JetBrains Mono, monospace', fontSize: '0.65rem', color: '#4A5568', ml: 'auto' }}>
                    {c.actual_contract_id || c.contract_id || '—'}
                  </Typography>
                </Box>
              ))}
              {selectedCustomers.length > 50 && (
                <Box sx={{ textAlign: 'center', py: 1, color: '#7A8BA8', fontSize: '0.72rem' }}>
                  + {selectedCustomers.length - 50} more...
                </Box>
              )}
            </Box>
          </>
        )}
      </DialogContent>

      <DialogActions sx={{ p: 2.5, gap: 1 }}>
        <Button onClick={onClose} sx={{ color: '#7A8BA8' }}>Cancel</Button>
        {operation && (
          <Button onClick={handleReset} variant="outlined" sx={{ color: '#7A8BA8', borderColor: 'rgba(0,180,255,0.2)' }}>
            Change Operation
          </Button>
        )}
        <Button
          variant="contained"
          onClick={handleLaunch}
          disabled={!operation || launching}
          startIcon={launching ? <CircularProgress size={16} sx={{ color: '#fff' }} /> : <FlashOn />}
          sx={{
            bgcolor: opMeta?.color || '#00B4FF',
            '&:hover': { bgcolor: opMeta?.color || '#00B4FF', opacity: 0.9 },
            fontWeight: 700, px: 3,
          }}
        >
          {launching ? 'Launching...' : `Launch ${opMeta?.label || 'Operation'}`}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function CustomersPage() {
  const gridRef = useRef(null);
  const [customers, setCustomers]           = useState([]);
  const [total, setTotal]                   = useState(0);
  const [stats, setStats]                   = useState(null);
  const [loading, setLoading]               = useState(false);
  const [envFilter, setEnvFilter]           = useState('');
  const [statusFilter, setStatusFilter]     = useState('');
  const [execFilter, setExecFilter]         = useState('');
  const [uploadOpen, setUploadOpen]         = useState(false);
  const [uploadFile, setUploadFile]         = useState(null);
  const [uploadEnv, setUploadEnv]           = useState('QAS');
  const [selectedRows, setSelectedRows]     = useState([]);
  const [quickOpOpen, setQuickOpOpen]       = useState(false);

  const COLUMN_DEFS = [
    {
      headerName: '', checkboxSelection: true, headerCheckboxSelection: true,
      width: 46, pinned: 'left', suppressMenu: true, resizable: false,
      cellStyle: { display: 'flex', alignItems: 'center', justifyContent: 'center' },
    },
    {
      headerName: 'UID', field: 'uid', width: 130, pinned: 'left',
      cellRenderer: (p) => (
        <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: '11px', color: '#81C784', userSelect: 'text', cursor: 'text' }}>
          {p.value || '—'}
        </span>
      ),
    },
    { headerName: 'End User ID', field: 'end_user_id', width: 130, cellRenderer: (p) => <span style={{ fontFamily: 'monospace', fontSize: 12, color: p.value ? '#E8F0FF' : '#4A5568', userSelect: 'text', cursor: 'text' }}>{p.value || '—'}</span> },
    {
      headerName: 'Contract ID', field: 'contract_id', width: 210,
      cellRenderer: (p) => (
        <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: '11px', color: p.value ? '#81C784' : '#4A5568', userSelect: 'text', cursor: 'text' }}>
          {p.value || '—'}
        </span>
      ),
    },
    {
      headerName: 'Actual Contract', field: 'actual_contract_id', width: 210,
      cellRenderer: (p) => (
        <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 11, color: p.value ? '#CE93D8' : '#4A5568', userSelect: 'text', cursor: 'text' }}>
          {p.value || '—'}
        </span>
      )
    },
    { headerName: 'Status', field: 'status', width: 100, cellRenderer: StatusCell },
    { headerName: 'Env', field: 'environment', width: 80, cellRenderer: EnvCell },
    {
      headerName: 'Journey', field: 'step_results', width: 340,
      cellRenderer: CustomerJourneyCell,
      sortable: false, filter: false,
      tooltipValueGetter: (p) => {
        const r = p.data?.step_results || {};
        return Object.entries(r)
          .filter(([k]) => k.endsWith('_STATUS'))
          .map(([k, v]) => `${k.replace('_STATUS', '')}: ${v}`)
          .join(' | ');
      },
    },
    {
      headerName: 'Execution ID', field: 'execution_id', width: 120,
      cellRenderer: (p) => <span style={{ fontFamily: 'monospace', fontSize: 11, color: '#4A5568' }}>{p.value ? p.value.slice(0, 8) + '...' : '—'}</span>
    },
    {
      headerName: 'Created', field: 'created_at', width: 140,
      valueFormatter: (p) => p.value ? format(new Date(p.value), 'MMM dd HH:mm:ss') : '',
    },
  ];

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = { limit: 2000 };
      if (envFilter) params.environment = envFilter;
      if (statusFilter) params.status = statusFilter;
      if (execFilter) params.execution_id = execFilter;
      const [cr, sr] = await Promise.all([customersApi.list(params), customersApi.stats()]);
      setCustomers(cr.data.items || []);
      setTotal(cr.data.total || 0);
      setStats(sr.data);
    } catch {
      toast.error('Failed to load customers');
    } finally {
      setLoading(false);
    }
  }, [envFilter, statusFilter, execFilter]);

  useEffect(() => { load(); }, [load]);

  const exportCsv = () => {
    if (gridRef.current?.api) {
      gridRef.current.api.exportDataAsCsv({ fileName: `customers_${Date.now()}.csv` });
    }
  };

  const handleUpload = async () => {
    if (!uploadFile) { toast.error('Select a file'); return; }
    try {
      const r = await customersApi.upload(uploadEnv, uploadFile);
      toast.success(`Imported ${r.data.created} customers`);
      setUploadOpen(false);
      load();
    } catch {
      toast.error('Upload failed');
    }
  };

  const handleSelectionChanged = useCallback(() => {
    const rows = gridRef.current?.api?.getSelectedRows() || [];
    setSelectedRows(rows);
  }, []);

  return (
    <Box className="animate-fade-in" sx={{ height: 'calc(100vh - 90px)', display: 'flex', flexDirection: 'column' }}>

      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2, flexShrink: 0 }}>
        <Box>
          <Typography variant="h5" fontWeight={800}>Customer Inventory</Typography>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.82rem' }}>
            {total.toLocaleString()} customers across all environments
            {selectedRows.length > 0 && (
              <Box component="span" sx={{ ml: 1.5, color: '#00B4FF', fontWeight: 700 }}>
                · {selectedRows.length} selected
              </Box>
            )}
          </Typography>
        </Box>
        <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
          {selectedRows.length > 0 && (
            <Button
              variant="contained"
              startIcon={<FlashOn />}
              onClick={() => setQuickOpOpen(true)}
              sx={{
                bgcolor: '#00B4FF', fontWeight: 700, fontSize: '0.82rem',
                boxShadow: '0 0 16px rgba(0,180,255,0.4)',
                '&:hover': { bgcolor: '#00B4FF', opacity: 0.9 },
                animation: 'pulse-glow 2s ease-in-out infinite',
              }}
            >
              Quick Operation ({selectedRows.length})
            </Button>
          )}
          <Button size="small" variant="outlined" startIcon={<Upload />} onClick={() => setUploadOpen(true)}>
            Import CSV
          </Button>
          <Button size="small" variant="outlined" startIcon={<Download />} onClick={exportCsv}>
            Export
          </Button>
          <IconButton size="small" onClick={load} sx={{ color: '#7A8BA8' }}>
            <Refresh fontSize="small" />
          </IconButton>
        </Box>
      </Box>

      {/* Stats */}
      {stats && (
        <Grid container spacing={1.5} sx={{ mb: 2, flexShrink: 0 }}>
          {[
            { label: 'Total', value: stats.total, color: '#00B4FF' },
            { label: 'Active', value: stats.active, color: '#00D68F' },
            { label: 'Failed', value: stats.failed, color: '#FF4D6D' },
            { label: 'Pending', value: stats.pending, color: '#FFAA00' },
          ].map(({ label, value, color }) => (
            <Grid item xs={3} key={label}>
              <Card sx={{ textAlign: 'center', py: 1.5 }}>
                <Typography sx={{ fontSize: '1.4rem', fontWeight: 800, color, lineHeight: 1 }}>{value ?? 0}</Typography>
                <Typography sx={{ fontSize: '0.72rem', color: '#7A8BA8', mt: 0.3 }}>{label}</Typography>
              </Card>
            </Grid>
          ))}
        </Grid>
      )}

      {/* Filters */}
      <Box sx={{ display: 'flex', gap: 1.5, mb: 2, flexShrink: 0, flexWrap: 'wrap' }}>
        <FormControl size="small" sx={{ minWidth: 130 }}>
          <InputLabel>Environment</InputLabel>
          <Select value={envFilter} label="Environment" onChange={e => setEnvFilter(e.target.value)}>
            <MenuItem value="">All</MenuItem>
            {['DEV', 'QAS', 'PROD'].map(e => <MenuItem key={e} value={e}>{e}</MenuItem>)}
          </Select>
        </FormControl>
        <FormControl size="small" sx={{ minWidth: 120 }}>
          <InputLabel>Status</InputLabel>
          <Select value={statusFilter} label="Status" onChange={e => setStatusFilter(e.target.value)}>
            <MenuItem value="">All</MenuItem>
            {['ACTIVE', 'FAILED', 'PENDING'].map(s => <MenuItem key={s} value={s}>{s}</MenuItem>)}
          </Select>
        </FormControl>
        <TextField
          size="small" label="Execution ID" placeholder="Filter by execution..."
          value={execFilter} onChange={e => setExecFilter(e.target.value)}
          sx={{ minWidth: 220 }}
        />
        {selectedRows.length > 0 && (
          <Button
            size="small" variant="text"
            onClick={() => gridRef.current?.api?.deselectAll()}
            sx={{ color: '#7A8BA8', fontSize: '0.75rem' }}
          >
            Clear selection
          </Button>
        )}
      </Box>

      {/* AG Grid */}
      <Box sx={{ flexGrow: 1, borderRadius: '12px', overflow: 'hidden', border: '1px solid rgba(0,180,255,0.12)' }}>
        <div className="ag-theme-alpine-dark" style={{ height: '100%', width: '100%' }}>
          <AgGridReact
            ref={gridRef}
            rowData={customers}
            columnDefs={COLUMN_DEFS}
            defaultColDef={{
              sortable: true, filter: true, resizable: true,
              cellStyle: { color: '#E8F0FF', fontSize: '13px', display: 'flex', alignItems: 'center' },
            }}
            rowSelection="multiple"
            suppressRowClickSelection={true}
            onSelectionChanged={handleSelectionChanged}
            loading={loading}
            pagination={true}
            paginationPageSize={100}
            animateRows={true}
          />
        </div>
      </Box>

      {/* Floating Quick-Op Banner (when rows selected) */}
      {selectedRows.length > 0 && (
        <Box sx={{
          position: 'fixed', bottom: 32, left: '50%', transform: 'translateX(-50%)',
          display: 'flex', alignItems: 'center', gap: 2,
          bgcolor: 'rgba(13,27,46,0.97)', border: '1px solid rgba(0,180,255,0.35)',
          borderRadius: '40px', px: 3, py: 1.5,
          boxShadow: '0 8px 40px rgba(0,180,255,0.25)',
          backdropFilter: 'blur(16px)', zIndex: 1300,
          animation: 'slideUp 0.2s ease-out',
        }}>
          <Chip
            label={`${selectedRows.length} selected`}
            sx={{ bgcolor: 'rgba(0,180,255,0.15)', color: '#00B4FF', fontWeight: 700 }}
          />
          <Typography sx={{ fontSize: '0.82rem', color: '#7A8BA8' }}>
            · {[...new Set(selectedRows.map(r => r.environment))].join(', ')}
          </Typography>
          <Button
            variant="contained" startIcon={<FlashOn />}
            onClick={() => setQuickOpOpen(true)}
            sx={{ bgcolor: '#00B4FF', fontWeight: 700, borderRadius: '20px', px: 2.5, '&:hover': { opacity: 0.9 } }}
          >
            Run Quick Operation
          </Button>
          <IconButton size="small" onClick={() => gridRef.current?.api?.deselectAll()} sx={{ color: '#7A8BA8' }}>
            <Close fontSize="small" />
          </IconButton>
        </Box>
      )}

      {/* Upload Dialog */}
      <Dialog open={uploadOpen} onClose={() => setUploadOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle>Import Customers from CSV</DialogTitle>
        <DialogContent sx={{ pt: 2 }}>
          <Alert severity="info" sx={{ mb: 2, fontSize: '0.75rem' }}>
            CSV must have columns: uid, end_user_id, contract_id, actual_contract_id
          </Alert>
          <FormControl size="small" fullWidth sx={{ mb: 2 }}>
            <InputLabel>Environment</InputLabel>
            <Select value={uploadEnv} label="Environment" onChange={e => setUploadEnv(e.target.value)}>
              <MenuItem value="DEV">DEV</MenuItem>
              <MenuItem value="QAS">QAS</MenuItem>
            </Select>
          </FormControl>
          <Button component="label" variant="outlined" fullWidth>
            {uploadFile ? uploadFile.name : 'Choose CSV File'}
            <input type="file" accept=".csv" hidden onChange={e => setUploadFile(e.target.files[0])} />
          </Button>
        </DialogContent>
        <DialogActions sx={{ p: 2 }}>
          <Button onClick={() => setUploadOpen(false)}>Cancel</Button>
          <Button variant="contained" onClick={handleUpload}>Import</Button>
        </DialogActions>
      </Dialog>

      {/* Quick Operation Dialog */}
      {quickOpOpen && (
        <QuickOperationDialog
          open={quickOpOpen}
          onClose={() => setQuickOpOpen(false)}
          selectedCustomers={selectedRows}
          onLaunched={load}
        />
      )}
    </Box>
  );
}
