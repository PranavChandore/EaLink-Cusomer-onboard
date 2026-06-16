import { useState, useEffect, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Box, Grid, Card, CardContent, Typography, Button, TextField,
  Select, MenuItem, FormControl, InputLabel, Slider, Chip,
  Dialog, DialogTitle, DialogContent, DialogActions,
  IconButton, Tooltip, Divider, Alert, CircularProgress,
  Tabs, Tab, Switch, FormControlLabel, Accordion, AccordionSummary, AccordionDetails,
} from '@mui/material';
import {
  Add, Delete, DragIndicator, PlayArrow, Save, FolderOpen,
  ExpandMore, Settings, Code, People, PersonAdd, CloudUpload,
  History, ArrowDownward, Edit, CheckCircle, AccountTree,
} from '@mui/icons-material';
import { executionsApi, workflowsApi, customersApi } from '../services/api';
import { useWorkflowStore } from '../store';
import toast from 'react-hot-toast';
import Editor from '@monaco-editor/react';

const OPERATION_META = {
  ONBOARD:       { color: '#4FC3F7', icon: '👤', label: 'Customer Onboard',    fields: [] },
  WALLET_TOPUP:  { color: '#81C784', icon: '💰', label: 'Wallet Top-Up',       fields: ['amount', 'paymentMode'] },
  PLAN_PURCHASE: { color: '#FFB74D', icon: '🛒', label: 'Plan Purchase (New)',  fields: ['plan_type', 'transaction_user'] },
  PLAN_RENEW:    { color: '#CE93D8', icon: '🔄', label: 'Plan Renew',           fields: ['plan_type'] },
  PLAN_CHANGE:   { color: '#F48FB1', icon: '🔀', label: 'Plan Change',          fields: ['plan_type'] },
  PLAN_C_RENEW:  { color: '#80DEEA', icon: '⚡', label: 'Plan Change+Renew',   fields: ['plan_type'] },
  REVERSAL:      { color: '#EF9A9A', icon: '↩️', label: 'Reversal',            fields: [] },
  WAIT:          { color: '#BCAAA4', icon: '⏳', label: 'Wait / Delay',         fields: ['duration_seconds'] },
};

const PLAN_TYPES = ['FIBER 75', 'FIBER 150', 'FIBER 200', 'FIBER 300'];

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

function StepCard({ step, index, onUpdate, onRemove }) {
  const meta = OPERATION_META[step.type] || { color: '#7A8BA8', icon: '●', label: step.type };
  const [showPayload, setShowPayload] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [payloadJson, setPayloadJson] = useState(
    JSON.stringify(step.payload_overrides || {}, null, 2)
  );

  // Local state for full payload template editor
  const [fullPayloadJson, setFullPayloadJson] = useState(
    JSON.stringify(step.full_payload_template || DEFAULT_TEMPLATES[step.type] || {}, null, 2)
  );

  // Sync state if template is updated from elsewhere
  useEffect(() => {
    if (step.full_payload_template) {
      setFullPayloadJson(JSON.stringify(step.full_payload_template, null, 2));
    } else {
      setFullPayloadJson(JSON.stringify(DEFAULT_TEMPLATES[step.type] || {}, null, 2));
    }
  }, [step.full_payload_template, step.type]);

  const update = (key, val) => onUpdate(step.id, { [key]: val });

  const savePayload = () => {
    try {
      const parsed = JSON.parse(payloadJson);
      update('payload_overrides', parsed);
      toast.success('Payload overrides saved');
    } catch {
      toast.error('Invalid JSON');
    }
  };

  const saveFullPayloadTemplate = () => {
    try {
      const parsed = JSON.parse(fullPayloadJson);
      update('full_payload_template', parsed);
      toast.success('Full payload template saved');
    } catch {
      toast.error('Invalid JSON template. Please correct it before saving.');
    }
  };

  // Compute the default payload preview based on current form values
  const getDefaultPayloadPreview = () => {
    const sampleUid = 'SAMPLE_UID';
    const sampleContract = 'SAMPLE_CONTRACT_ID';
    const overrides = step.payload_overrides || {};

    try {
      const template = DEFAULT_TEMPLATES[step.type];
      if (!template) return {};

      // Deep-merge overrides into the template for preview
      const deepMerge = (base, ovr) => {
        if (!ovr || typeof ovr !== 'object') return base;
        const result = { ...base };
        for (const k of Object.keys(ovr)) {
          if (typeof ovr[k] === 'object' && ovr[k] !== null && !Array.isArray(ovr[k]) && typeof result[k] === 'object') {
            result[k] = deepMerge(result[k], ovr[k]);
          } else {
            result[k] = ovr[k];
          }
        }
        return result;
      };

      // Convert template to string and resolve placeholders for preview
      let preview = JSON.parse(JSON.stringify(template));

      // Apply amount override for topup
      if (step.type === 'WALLET_TOPUP' && step.amount) {
        preview.amount = step.amount;
      }
      if (step.type === 'WALLET_TOPUP' && overrides.paymentMode) {
        preview.paymentMode = overrides.paymentMode;
      }

      // Apply plan_type for plan operations
      const planType = step.plan_type || (step.type === 'PLAN_PURCHASE' ? 'FIBER 75' : 'FIBER 150');
      if (preview.planOperation?.[0]?.items) {
        preview.planOperation[0].items = preview.planOperation[0].items.map(item => ({
          ...item,
          characteristic: item.characteristic?.map(ch => ({
            ...ch,
            value: ch.value?.map(v => ({ value: planType }))
          }))
        }));
      }

      // Replace template placeholders for preview
      let previewStr = JSON.stringify(preview, null, 2)
        .replace(/\{\{uid\}\}/g, sampleUid)
        .replace(/\{\{contract_id\}\}/g, sampleContract)
        .replace(/\{\{tx_id\}\}/g, 'TX_' + Date.now())
        .replace(/\{\{timestamp\}\}/g, new Date().toISOString());

      return JSON.parse(previewStr);
    } catch {
      return DEFAULT_TEMPLATES[step.type] || {};
    }
  };

  return (
    <Card sx={{
      border: `1px solid ${meta.color}30`,
      bgcolor: `${meta.color}08`,
      borderRadius: '12px',
      transition: 'all 0.2s',
      '&:hover': { borderColor: `${meta.color}60`, boxShadow: `0 0 16px ${meta.color}15` },
    }}>
      <CardContent sx={{ p: 2 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mb: 1.5 }}>
          <DragIndicator sx={{ color: '#4A5568', cursor: 'grab', flexShrink: 0 }} />
          <Box sx={{
            width: 32, height: 32, borderRadius: '8px',
            bgcolor: `${meta.color}20`, display: 'flex', alignItems: 'center',
            justifyContent: 'center', fontSize: 16, flexShrink: 0,
          }}>
            {meta.icon}
          </Box>
          <Box sx={{ flexGrow: 1 }}>
            <Typography sx={{ fontWeight: 700, fontSize: '0.85rem', color: '#E8F0FF' }}>
              Step {index + 1}: {meta.label}
            </Typography>
            <Chip
              label={step.type}
              size="small"
              sx={{ height: 18, fontSize: '0.6rem', bgcolor: `${meta.color}20`, color: meta.color }}
            />
          </Box>
          <IconButton size="small" onClick={() => onRemove(step.id)} sx={{ color: '#FF4D6D' }}>
            <Delete fontSize="small" />
          </IconButton>
        </Box>

        {/* Step-specific fields */}
        <Grid container spacing={1.5}>
          {step.type !== 'WAIT' && (
            <Grid item xs={12}>
              <Box sx={{ display: 'flex', gap: 2, mb: 1.5, flexWrap: 'wrap', alignItems: 'center' }}>
                <Box sx={{ flexGrow: 1, minWidth: 120 }}>
                  <TextField
                    label="Customer Count"
                    type="number"
                    value={step.count || ''}
                    onChange={(e) => update('count', parseInt(e.target.value) || 0)}
                    size="small" fullWidth
                    inputProps={{ min: 1 }}
                    helperText={step._countManuallySet ? '✎ Manually set' : ''}
                  />
                </Box>

                {/* Segmented Mode Selector */}
                <Box sx={{ display: 'flex', bgcolor: 'rgba(0,0,0,0.25)', borderRadius: '20px', p: 0.5, border: '1px solid rgba(255,255,255,0.05)', flexShrink: 0 }}>
                  <Button
                    size="small"
                    onClick={() => update('use_full_payload', false)}
                    sx={{
                      fontSize: '0.7rem', py: 0.4, px: 2, borderRadius: '16px',
                      textTransform: 'none', minWidth: 'auto',
                      bgcolor: !step.use_full_payload ? `${meta.color}20` : 'transparent',
                      color: !step.use_full_payload ? meta.color : '#7A8BA8',
                      '&:hover': { bgcolor: !step.use_full_payload ? `${meta.color}30` : 'rgba(255,255,255,0.05)' }
                    }}
                  >
                    Form Fields
                  </Button>
                  <Button
                    size="small"
                    onClick={() => {
                      const updates = { use_full_payload: true };
                      if (!step.full_payload_template) {
                        updates.full_payload_template = DEFAULT_TEMPLATES[step.type] || {};
                      }
                      onUpdate(step.id, updates);
                    }}
                    sx={{
                      fontSize: '0.7rem', py: 0.4, px: 2, borderRadius: '16px',
                      textTransform: 'none', minWidth: 'auto',
                      bgcolor: step.use_full_payload ? `${meta.color}20` : 'transparent',
                      color: step.use_full_payload ? meta.color : '#7A8BA8',
                      '&:hover': { bgcolor: step.use_full_payload ? `${meta.color}30` : 'rgba(255,255,255,0.05)' }
                    }}
                  >
                    Full Payload
                  </Button>
                </Box>
              </Box>
            </Grid>
          )}

          {!step.use_full_payload && step.type === 'WALLET_TOPUP' && (
            <>
              <Grid item xs={6}>
                <TextField
                  label="Amount (IQD)"
                  type="number"
                  value={step.amount || ''}
                  onChange={(e) => update('amount', parseFloat(e.target.value) || 0)}
                  size="small" fullWidth
                />
              </Grid>
              <Grid item xs={6}>
                <FormControl size="small" fullWidth>
                  <InputLabel>Payment Mode</InputLabel>
                  <Select
                    value={step.payload_overrides?.paymentMode || 'CASH'}
                    label="Payment Mode"
                    onChange={(e) => update('payload_overrides', { ...step.payload_overrides, paymentMode: e.target.value })}
                  >
                    {['CASH', 'EW', 'CC'].map((m) => <MenuItem key={m} value={m}>{m}</MenuItem>)}
                  </Select>
                </FormControl>
              </Grid>
            </>
          )}

          {!step.use_full_payload && ['PLAN_PURCHASE', 'PLAN_RENEW', 'PLAN_CHANGE', 'PLAN_C_RENEW'].includes(step.type) && (
            <Grid item xs={6}>
              <FormControl size="small" fullWidth>
                <InputLabel>Plan Type</InputLabel>
                <Select
                  value={step.plan_type || (step.type === 'PLAN_PURCHASE' ? 'FIBER 75' : 'FIBER 150')}
                  label="Plan Type"
                  onChange={(e) => update('plan_type', e.target.value)}
                >
                  {PLAN_TYPES.map((t) => <MenuItem key={t} value={t}>{t}</MenuItem>)}
                </Select>
              </FormControl>
            </Grid>
          )}

          {!step.use_full_payload && step.type === 'PLAN_PURCHASE' && (
            <Grid item xs={6}>
              <TextField
                label="Transaction User"
                value={step.transaction_user || 'CM'}
                onChange={(e) => update('transaction_user', e.target.value)}
                size="small" fullWidth
              />
            </Grid>
          )}

          {!step.use_full_payload && ['PLAN_RENEW', 'PLAN_CHANGE', 'PLAN_C_RENEW'].includes(step.type) && (
            <Grid item xs={12}>
              <FormControlLabel
                control={
                  <Switch
                    checked={step.use_hana_contract !== false}
                    onChange={(e) => update('use_hana_contract', e.target.checked)}
                    size="small"
                  />
                }
                label={<Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8' }}>Use HANA Actual Contract</Typography>}
              />
            </Grid>
          )}

          {step.type === 'WAIT' && (
            <Grid item xs={12}>
              <Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8', mb: 1 }}>
                Duration: {Math.floor((step.duration_seconds || 300) / 60)}m {(step.duration_seconds || 300) % 60}s
              </Typography>
              <Slider
                value={step.duration_seconds || 300}
                onChange={(_, v) => update('duration_seconds', v)}
                min={30} max={1800} step={30}
                sx={{ color: meta.color }}
              />
            </Grid>
          )}

          {step.type !== 'WAIT' && step.use_full_payload && (
            <Grid item xs={12}>
              <Box sx={{ mt: 1 }}>
                <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', mb: 1, fontWeight: 600 }}>
                  Full Payload Template JSON (supports placeholders)
                </Typography>
                <Box sx={{ borderRadius: '8px', overflow: 'hidden', border: `1px solid ${meta.color}30`, mb: 1 }}>
                  <Editor
                    height="240px"
                    language="json"
                    value={fullPayloadJson}
                    onChange={setFullPayloadJson}
                    theme="vs-dark"
                    options={{ minimap: { enabled: false }, fontSize: 12, lineNumbers: 'on', scrollBeyondLastLine: false }}
                  />
                </Box>
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 1 }}>
                  <Typography sx={{ fontSize: '0.68rem', color: '#7A8BA8' }}>
                    Placeholders: <code>{"{{uid}}"}</code>, <code>{"{{contract_id}}"}</code>, <code>{"{{tx_id}}"}</code>, <code>{"{{timestamp}}"}</code>
                  </Typography>
                  <Button
                    size="small" variant="contained"
                    onClick={saveFullPayloadTemplate}
                    sx={{ fontSize: '0.72rem', bgcolor: meta.color, '&:hover': { opacity: 0.9 } }}
                    startIcon={<CheckCircle fontSize="small" />}
                  >
                    Save Payload Template
                  </Button>
                </Box>
              </Box>
            </Grid>
          )}
        </Grid>

        {/* ── Form Fields mode: Payload Overrides + Default Preview ── */}
        {!step.use_full_payload && step.type !== 'WAIT' && (
          <Box sx={{ mt: 2 }}>
            <Divider sx={{ mb: 1.5, borderColor: 'rgba(0,180,255,0.1)' }} />

            {/* Payload Overrides */}
            <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 1 }}>
              <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', fontWeight: 600 }}>
                Payload Overrides <span style={{ color: '#4A5568', fontWeight: 400 }}>(merged on top of default)</span>
              </Typography>
              <Button
                size="small"
                onClick={() => setShowPreview((v) => !v)}
                sx={{
                  fontSize: '0.68rem', textTransform: 'none', color: showPreview ? meta.color : '#7A8BA8',
                  border: '1px solid', borderColor: showPreview ? `${meta.color}60` : 'rgba(0,180,255,0.15)',
                  borderRadius: '16px', px: 1.5, py: 0.3,
                }}
                startIcon={<Code fontSize="small" />}
              >
                {showPreview ? 'Hide' : 'Preview'} Full Payload
              </Button>
            </Box>

            <Box sx={{ borderRadius: '8px', overflow: 'hidden', border: '1px solid rgba(0,180,255,0.15)' }}>
              <Editor
                height="140px"
                language="json"
                value={payloadJson}
                onChange={setPayloadJson}
                theme="vs-dark"
                options={{ minimap: { enabled: false }, fontSize: 12, lineNumbers: 'off', scrollBeyondLastLine: false }}
              />
            </Box>
            <Button size="small" onClick={savePayload} sx={{ mt: 1, fontSize: '0.72rem' }} startIcon={<CheckCircle fontSize="small" />}>
              Apply Overrides
            </Button>

            {/* Full Payload Preview (read-only, computed from form values + overrides) */}
            {showPreview && (
              <Box sx={{ mt: 2 }}>
                <Typography sx={{ fontSize: '0.72rem', color: meta.color, mb: 0.5, fontWeight: 600 }}>
                  🔍 Full Payload Preview (sample — {'{{uid}}'} &amp; {'{{contract_id}}'} shown as placeholders)
                </Typography>
                <Box sx={{
                  bgcolor: 'rgba(0,0,0,0.35)', borderRadius: '8px', p: 1.5,
                  border: `1px solid ${meta.color}30`,
                  fontFamily: 'JetBrains Mono, monospace', fontSize: '0.68rem',
                  color: '#81C784', maxHeight: 300, overflow: 'auto',
                }}>
                  <pre style={{ margin: 0 }}>{JSON.stringify(getDefaultPayloadPreview(), null, 2)}</pre>
                </Box>
                <Typography sx={{ fontSize: '0.65rem', color: '#4A5568', mt: 0.5 }}>
                  ℹ️ Switch to "Full Payload" mode to send a completely custom JSON structure.
                </Typography>
              </Box>
            )}
          </Box>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Customer Source Panel ─────────────────────────────────────────────────────

function CustomerSourcePanel({ source, onChange, environment }) {
  const [prevExecutions, setPrevExecutions] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadInfo, setUploadInfo] = useState(null);

  const handleCsvUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const res = await customersApi.upload(environment, file);
      const uids = res.data.uids || [];
      setUploadInfo({ count: res.data.created || uids.length, file: file.name });
      onChange({ ...source, source: 'upload', uids, count: uids.length });
      toast.success(`Loaded ${uids.length} customer UIDs from CSV`);
    } catch {
      toast.error('CSV upload failed — ensure file has a uid column');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  useEffect(() => {
    executionsApi.list({ limit: 20, status: 'COMPLETED' }).then((r) => {
      setPrevExecutions(r.data.items || []);
    }).catch(() => {});
  }, []);

  return (
    <Card sx={{ mb: 2 }}>
      <CardContent sx={{ p: 2.5 }}>
        <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 2, display: 'block' }}>
          Customer Source
        </Typography>

        <Grid container spacing={1}>
          {[
            { value: 'new', label: 'Create New', icon: <PersonAdd sx={{ fontSize: 18 }} /> },
            { value: 'existing', label: 'Existing', icon: <People sx={{ fontSize: 18 }} /> },
            { value: 'upload', label: 'Upload CSV', icon: <CloudUpload sx={{ fontSize: 18 }} /> },
            { value: 'previous', label: 'Previous Run', icon: <History sx={{ fontSize: 18 }} /> },
          ].map(({ value, label, icon }) => (
            <Grid item xs={6} key={value}>
              <Box
                onClick={() => onChange({ ...source, source: value })}
                sx={{
                  p: 1.5, borderRadius: '10px', cursor: 'pointer', textAlign: 'center',
                  border: source.source === value ? '1px solid #00B4FF' : '1px solid rgba(0,180,255,0.1)',
                  bgcolor: source.source === value ? 'rgba(0,180,255,0.1)' : 'transparent',
                  transition: 'all 0.15s',
                  '&:hover': { borderColor: 'rgba(0,180,255,0.4)', bgcolor: 'rgba(0,180,255,0.05)' },
                }}
              >
                <Box sx={{ color: source.source === value ? '#00B4FF' : '#7A8BA8', mb: 0.5 }}>{icon}</Box>
                <Typography sx={{ fontSize: '0.75rem', fontWeight: 600, color: source.source === value ? '#E8F0FF' : '#7A8BA8' }}>
                  {label}
                </Typography>
              </Box>
            </Grid>
          ))}
        </Grid>

        <Box sx={{ mt: 2 }}>
          {source.source === 'new' && (
            <TextField
              label="Number of Customers to Create"
              type="number"
              value={source.count || 10}
              onChange={(e) => onChange({ ...source, count: parseInt(e.target.value) || 10 })}
              size="small" fullWidth inputProps={{ min: 1, max: 5000 }}
            />
          )}

          {source.source === 'existing' && (
            <Grid container spacing={1.5}>
              <Grid item xs={6}>
                <FormControl size="small" fullWidth>
                  <InputLabel>Status Filter</InputLabel>
                  <Select
                    value={source.filter_status || 'ACTIVE'}
                    label="Status Filter"
                    onChange={(e) => onChange({ ...source, filter_status: e.target.value })}
                  >
                    <MenuItem value="ACTIVE">Active</MenuItem>
                    <MenuItem value="PENDING">Pending</MenuItem>
                    <MenuItem value="FAILED">Failed</MenuItem>
                  </Select>
                </FormControl>
              </Grid>
              <Grid item xs={6}>
                <TextField
                  label="Max Count"
                  type="number"
                  value={source.count || 100}
                  onChange={(e) => onChange({ ...source, count: parseInt(e.target.value) || 100 })}
                  size="small" fullWidth
                />
              </Grid>
            </Grid>
          )}

          {source.source === 'previous' && (
            <FormControl size="small" fullWidth>
              <InputLabel>Select Execution</InputLabel>
              <Select
                value={source.execution_id || ''}
                label="Select Execution"
                onChange={(e) => onChange({ ...source, execution_id: e.target.value })}
              >
                {prevExecutions.map((ex) => (
                  <MenuItem key={ex.id} value={ex.id}>
                    {ex.name} — {ex.environment} ({ex.success_count} customers)
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
          )}

          {source.source === 'upload' && (
            <Box>
              <Button
                variant="outlined"
                component="label"
                fullWidth
                disabled={uploading}
                startIcon={uploading ? <CircularProgress size={16} /> : <CloudUpload />}
                sx={{ mb: 1 }}
              >
                {uploading ? 'Uploading...' : 'Choose CSV File'}
                <input type="file" accept=".csv" hidden onChange={handleCsvUpload} />
              </Button>
              {uploadInfo && (
                <Alert severity="success" sx={{ fontSize: '0.72rem' }}>
                  {uploadInfo.count} UIDs loaded from <strong>{uploadInfo.file}</strong>
                </Alert>
              )}
              <Typography sx={{ fontSize: '0.68rem', color: '#7A8BA8', mt: 1 }}>
                CSV must include a <code>uid</code> column (optional: contract_id, actual_contract_id)
              </Typography>
            </Box>
          )}
        </Box>
      </CardContent>
    </Card>
  );
}

// ─── Workflow Visual Preview ───────────────────────────────────────────────────

function WorkflowPreview({ steps }) {
  return (
    <Box sx={{ py: 1 }}>
      {steps.map((step, i) => {
        const meta = OPERATION_META[step.type] || { color: '#7A8BA8', label: step.type };
        const val = step.type === 'WAIT'
          ? `${Math.floor((step.duration_seconds || 300) / 60)}MIN`
          : step.count || '?';
        return (
          <Box key={step.id} sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
            <Box sx={{
              px: 2.5, py: 1, borderRadius: '20px',
              border: `1px solid ${meta.color}60`,
              bgcolor: `${meta.color}12`,
              display: 'inline-flex', alignItems: 'center', gap: 1,
            }}>
              <Box sx={{ fontSize: 14 }}>{meta.icon}</Box>
              <Typography sx={{ fontWeight: 700, fontSize: '0.8rem', color: meta.color }}>
                {step.type === 'WAIT' ? `WAIT(${val})` : `${step.type}(${val})`}
              </Typography>
            </Box>
            {i < steps.length - 1 && (
              <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', py: 0.5 }}>
                <Box sx={{ width: 1, height: 12, bgcolor: 'rgba(0,180,255,0.2)' }} />
                <ArrowDownward sx={{ fontSize: 14, color: '#00B4FF', opacity: 0.5 }} />
              </Box>
            )}
          </Box>
        );
      })}
    </Box>
  );
}

// ─── Main Workflow Page ────────────────────────────────────────────────────────

export default function WorkflowPage() {
  const navigate = useNavigate();
  const {
    steps, workflowName, environment, concurrency, customerSource,
    setWorkflowName, setEnvironment, setConcurrency, setCustomerSource,
    addStep, removeStep, updateStep, clearWorkflow, loadTemplate, loadPlanRenewTemplate, getWorkflowPayload,
  } = useWorkflowStore();

  const [searchParams] = useSearchParams();

  const [launching, setLaunching] = useState(false);
  const [saveDialogOpen, setSaveDialogOpen] = useState(false);
  const [loadDialogOpen, setLoadDialogOpen] = useState(false);
  const [templates, setTemplates] = useState([]);
  const [saveName, setSaveName] = useState('');
  const [preflight, setPreflight] = useState(null);
  const [preflightLoading, setPreflightLoading] = useState(false);

  const loadTemplates = async () => {
    try {
      const r = await workflowsApi.list();
      setTemplates(r.data);
    } catch {}
  };

  useEffect(() => { loadTemplates(); }, []);

  useEffect(() => {
    if (searchParams.get('template') === 'plan_renew') {
      loadPlanRenewTemplate();
    }
  }, [searchParams, loadPlanRenewTemplate]);

  const runPreflight = useCallback(async () => {
    if (steps.length === 0) { setPreflight(null); return; }
    setPreflightLoading(true);
    try {
      const payload = getWorkflowPayload();
      const res = await executionsApi.preflight(payload);
      setPreflight(res.data);
    } catch {
      setPreflight(null);
    } finally {
      setPreflightLoading(false);
    }
  }, [steps, workflowName, environment, concurrency, customerSource, getWorkflowPayload]);

  useEffect(() => {
    const t = setTimeout(runPreflight, 600);
    return () => clearTimeout(t);
  }, [runPreflight]);

  // Resolve the actual customer count from the source config
  const getResolvedCustomerCount = () => {
    if (customerSource.source === 'new') return customerSource.count || 1;
    if (customerSource.source === 'upload') return customerSource.uids?.length || 0;
    if (customerSource.source === 'existing') return customerSource.count || 100;
    if (customerSource.source === 'previous') return customerSource.count || 100;
    return 1;
  };

  // Validate workflow step ordering and emit warnings
  const getStepOrderWarnings = () => {
    const warnings = [];
    const ORDER = ['ONBOARD', 'WALLET_TOPUP', 'PLAN_PURCHASE', 'WAIT'];
    const typeSeq = steps.map((s) => s.type.toUpperCase());

    // Check if TOPUP comes before ONBOARD
    const topupIdx = typeSeq.findIndex((t) => t === 'WALLET_TOPUP');
    const onboardIdx = typeSeq.findIndex((t) => t === 'ONBOARD');
    if (topupIdx >= 0 && onboardIdx >= 0 && topupIdx < onboardIdx) {
      warnings.push('WALLET_TOPUP should come after ONBOARD');
    }

    // Check if PLAN_PURCHASE comes before ONBOARD or TOPUP
    const purchaseIdx = typeSeq.findIndex((t) => t === 'PLAN_PURCHASE');
    if (purchaseIdx >= 0 && onboardIdx >= 0 && purchaseIdx < onboardIdx) {
      warnings.push('PLAN_PURCHASE should come after ONBOARD');
    }
    if (purchaseIdx >= 0 && topupIdx >= 0 && purchaseIdx < topupIdx) {
      warnings.push('PLAN_PURCHASE should come after WALLET_TOPUP');
    }

    // Check if PLAN_RENEW/CHANGE comes before PLAN_PURCHASE
    const renewIdx = typeSeq.findIndex((t) => ['PLAN_RENEW', 'PLAN_CHANGE', 'PLAN_C_RENEW'].includes(t));
    if (renewIdx >= 0 && purchaseIdx >= 0 && renewIdx < purchaseIdx) {
      warnings.push('PLAN_RENEW/CHANGE should come after PLAN_PURCHASE');
    }

    // Check if PLAN_RENEW appears without a WAIT step between PURCHASE and RENEW
    if (renewIdx >= 0 && purchaseIdx >= 0 && renewIdx > purchaseIdx) {
      const hasWaitBetween = typeSeq.slice(purchaseIdx + 1, renewIdx).includes('WAIT');
      if (!hasWaitBetween) {
        warnings.push('Recommended: Add a WAIT step between PLAN_PURCHASE and PLAN_RENEW to allow subscription activation');
      }
    }

    return warnings;
  };

  const handleAddStep = (type) => {
    const count = getResolvedCustomerCount();
    addStep({ type, count: count > 0 ? count : 1 });
  };

  const handleLaunch = async () => {
    if (steps.length === 0) { toast.error('Add at least one step to the workflow'); return; }
    if (customerSource.source === 'upload' && !(customerSource.uids?.length)) {
      toast.error('Upload a CSV file with customer UIDs first');
      return;
    }
    setLaunching(true);
    try {
      const payload = getWorkflowPayload();
      const res = await executionsApi.create(payload);
      toast.success('Execution started!');
      navigate(`/execution/${res.data.id}`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Failed to launch execution');
    } finally {
      setLaunching(false);
    }
  };

  const handleSave = async () => {
    try {
      await workflowsApi.save({ name: saveName || workflowName, steps, default_concurrency: concurrency });
      toast.success('Workflow template saved!');
      setSaveDialogOpen(false);
      loadTemplates();
    } catch (e) {
      toast.error('Failed to save template');
    }
  };

  return (
    <Box className="animate-fade-in">
      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 3 }}>
        <Box>
          <Typography variant="h5" fontWeight={800}>Workflow Builder</Typography>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.82rem', mt: 0.3 }}>
            Design your bulk execution workflow step by step
          </Typography>
        </Box>
        <Box sx={{ display: 'flex', gap: 1 }}>
          <Button variant="outlined" size="small" startIcon={<FolderOpen />} onClick={() => { setLoadDialogOpen(true); loadTemplates(); }}>
            Load
          </Button>
          <Button variant="outlined" size="small" startIcon={<Save />} onClick={() => setSaveDialogOpen(true)}>
            Save
          </Button>
          <Button
            variant="contained" startIcon={launching ? <CircularProgress size={16} sx={{ color: '#fff' }} /> : <PlayArrow />}
            onClick={handleLaunch} disabled={launching || steps.length === 0}
            sx={{ px: 3 }}
          >
            Launch Execution
          </Button>
        </Box>
      </Box>

      <Grid container spacing={2.5}>
        {/* LEFT: Config */}
        <Grid item xs={12} md={3}>
          {/* Workflow Settings */}
          <Card sx={{ mb: 2 }}>
            <CardContent sx={{ p: 2.5 }}>
              <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 2, display: 'block' }}>Settings</Typography>
              <TextField
                label="Workflow Name" value={workflowName}
                onChange={(e) => setWorkflowName(e.target.value)}
                size="small" fullWidth sx={{ mb: 1.5 }}
              />
              <FormControl size="small" fullWidth sx={{ mb: 1.5 }}>
                <InputLabel>Environment</InputLabel>
                <Select value={environment} label="Environment" onChange={(e) => setEnvironment(e.target.value)}>
                  <MenuItem value="DEV">
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: '#4FC3F7' }} />
                      Development (DEV)
                    </Box>
                  </MenuItem>
                  <MenuItem value="QAS">
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: '#00D68F' }} />
                      Quality Assurance (QAS)
                    </Box>
                  </MenuItem>
                  <MenuItem value="PROD" disabled>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: '#FF4D6D' }} />
                      Production (PROD) — Locked
                    </Box>
                  </MenuItem>
                </Select>
              </FormControl>
              <Typography sx={{ fontSize: '0.78rem', color: '#7A8BA8', mb: 0.5 }}>
                Concurrency: <strong style={{ color: '#00B4FF' }}>{concurrency}</strong> workers
              </Typography>
              <Slider
                value={concurrency} onChange={(_, v) => setConcurrency(v)}
                min={1} max={200} step={5}
                marks={[{ value: 50, label: '50' }, { value: 100, label: '100' }]}
                sx={{ color: '#00B4FF' }}
              />
            </CardContent>
          </Card>

          {/* Customer Source */}
          <CustomerSourcePanel source={customerSource} onChange={setCustomerSource} environment={environment} />

          {/* Workflow Preview */}
          {steps.length > 0 && (
            <Card>
              <CardContent sx={{ p: 2.5 }}>
                <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 2, display: 'block' }}>
                  Flow Preview
                </Typography>
                <WorkflowPreview steps={steps} />
              </CardContent>
            </Card>
          )}
        </Grid>

        {/* CENTER: Step Builder */}
        <Grid item xs={12} md={6}>
          {/* Add Step buttons */}
          <Card sx={{ mb: 2 }}>
            <CardContent sx={{ p: 2 }}>
              <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 1.5, display: 'block' }}>
                Add Step
              </Typography>
              <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                {Object.entries(OPERATION_META).map(([type, meta]) => (
                  <Button
                    key={type}
                    size="small"
                    onClick={() => handleAddStep(type)}
                    sx={{
                      fontSize: '0.72rem', fontWeight: 600, py: 0.8, px: 1.5,
                      borderRadius: '20px',
                      border: `1px solid ${meta.color}40`,
                      color: meta.color,
                      bgcolor: `${meta.color}0D`,
                      '&:hover': { bgcolor: `${meta.color}20`, borderColor: meta.color },
                    }}
                  >
                    {meta.icon} {type}
                  </Button>
                ))}
              </Box>
            </CardContent>
          </Card>

          {/* Step order warnings */}
          {steps.length > 1 && getStepOrderWarnings().map((w, i) => (
            <Alert key={i} severity="warning" sx={{ mb: 1.5, fontSize: '0.75rem', py: 0.5 }}>{w}</Alert>
          ))}

          {/* Steps List */}
          {steps.length === 0 ? (
            <Box sx={{
              textAlign: 'center', py: 8,
              border: '2px dashed rgba(0,180,255,0.15)', borderRadius: '16px',
              color: '#4A5568',
            }}>
              <AccountTree sx={{ fontSize: 48, mb: 1, opacity: 0.3, color: '#00B4FF' }} />
              <Typography sx={{ fontWeight: 600, mb: 1 }}>No steps added yet</Typography>
              <Typography sx={{ fontSize: '0.82rem' }}>Click the buttons above to add workflow steps</Typography>
            </Box>
          ) : (
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
              {steps.map((step, i) => (
                <StepCard
                  key={step.id}
                  step={step}
                  index={i}
                  onUpdate={updateStep}
                  onRemove={removeStep}
                />
              ))}
            </Box>
          )}
        </Grid>

        {/* RIGHT: Summary */}
        <Grid item xs={12} md={3}>
          <Card sx={{ position: 'sticky', top: 0 }}>
            <CardContent sx={{ p: 2.5 }}>
              <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 2, display: 'block' }}>
                Execution Summary
              </Typography>

              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
                <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Typography sx={{ fontSize: '0.8rem', color: '#7A8BA8' }}>Environment</Typography>
                  <Chip label={environment} size="small" sx={{
                    height: 20, fontSize: '0.65rem', fontWeight: 700,
                    bgcolor: environment === 'QAS' ? 'rgba(0,214,143,0.12)' : 'rgba(79,195,247,0.12)',
                    color: environment === 'QAS' ? '#00D68F' : '#4FC3F7',
                  }} />
                </Box>
                <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Typography sx={{ fontSize: '0.8rem', color: '#7A8BA8' }}>Steps</Typography>
                  <Typography sx={{ fontSize: '0.8rem', fontWeight: 700, color: '#E8F0FF' }}>{steps.length}</Typography>
                </Box>
                <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Typography sx={{ fontSize: '0.8rem', color: '#7A8BA8' }}>Customers</Typography>
                  <Typography sx={{ fontSize: '0.8rem', fontWeight: 700, color: '#E8F0FF' }}>
                    {customerSource.source === 'new'
                      ? customerSource.count || 10
                      : customerSource.source === 'upload'
                      ? (customerSource.uids?.length || 0)
                      : customerSource.source}
                  </Typography>
                </Box>
                <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Typography sx={{ fontSize: '0.8rem', color: '#7A8BA8' }}>Concurrency</Typography>
                  <Typography sx={{ fontSize: '0.8rem', fontWeight: 700, color: '#00B4FF' }}>{concurrency} workers</Typography>
                </Box>
              </Box>

              <Divider sx={{ my: 2, borderColor: 'rgba(0,180,255,0.1)' }} />

              {preflightLoading && (
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
                  <CircularProgress size={14} sx={{ color: '#00B4FF' }} />
                  <Typography sx={{ fontSize: '0.72rem', color: '#7A8BA8' }}>Checking eligibility...</Typography>
                </Box>
              )}

              {preflight && !preflightLoading && (
                <Box sx={{ mb: 2 }}>
                  <Alert severity="info" sx={{ fontSize: '0.72rem', mb: 1 }}>
                    Customers: <strong>{preflight.customer_count}</strong> ·
                    API calls: <strong>{preflight.total_api_calls}</strong>
                    {preflight.using_sqlite && (
                      <> · SQLite cap: <strong>{preflight.effective_concurrency_cap}</strong></>
                    )}
                  </Alert>
                  {preflight.steps?.map((s) => (
                    <Typography key={s.operation} sx={{ fontSize: '0.7rem', color: '#7A8BA8', mb: 0.3 }}>
                      {s.operation}: <strong style={{ color: '#00D68F' }}>{s.eligible_count}</strong>/{s.configured_count} eligible
                    </Typography>
                  ))}
                  {preflight.warnings?.map((w, i) => (
                    <Alert key={i} severity="warning" sx={{ fontSize: '0.68rem', mt: 0.5, py: 0 }}>
                      {w}
                    </Alert>
                  ))}
                </Box>
              )}

              {steps.length > 0 && !preflight && !preflightLoading && (
                <Alert severity="info" sx={{ fontSize: '0.75rem', mb: 2 }}>
                  Total API calls ≈ {steps.filter(s => s.type !== 'WAIT').reduce((a, s) => a + (s.count || customerSource.count || 10), 0)}
                </Alert>
              )}

              <Button
                fullWidth variant="contained"
                startIcon={launching ? <CircularProgress size={16} sx={{ color: '#fff' }} /> : <PlayArrow />}
                onClick={handleLaunch} disabled={launching || steps.length === 0}
                sx={{ py: 1.2, fontSize: '0.9rem' }}
              >
                Launch
              </Button>
              <Button fullWidth variant="text" size="small" onClick={clearWorkflow} sx={{ mt: 1, color: '#FF4D6D', fontSize: '0.75rem' }}>
                Clear All
              </Button>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Save Dialog */}
      <Dialog open={saveDialogOpen} onClose={() => setSaveDialogOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle>Save Workflow Template</DialogTitle>
        <DialogContent>
          <TextField
            label="Template Name" fullWidth
            value={saveName || workflowName}
            onChange={(e) => setSaveName(e.target.value)}
            sx={{ mt: 1 }} size="small"
          />
        </DialogContent>
        <DialogActions sx={{ p: 2 }}>
          <Button onClick={() => setSaveDialogOpen(false)}>Cancel</Button>
          <Button variant="contained" onClick={handleSave}>Save</Button>
        </DialogActions>
      </Dialog>

      {/* Load Dialog */}
      <Dialog open={loadDialogOpen} onClose={() => setLoadDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Load Workflow Template</DialogTitle>
        <DialogContent>
          {templates.length === 0 ? (
            <Typography sx={{ color: '#7A8BA8', py: 2, textAlign: 'center' }}>No saved templates</Typography>
          ) : (
            templates.map((t) => (
              <Box
                key={t.id}
                onClick={() => { loadTemplate(t); setLoadDialogOpen(false); toast.success(`Loaded "${t.name}"`); }}
                sx={{
                  p: 2, mb: 1, borderRadius: '10px', cursor: 'pointer',
                  border: '1px solid rgba(0,180,255,0.1)',
                  '&:hover': { bgcolor: 'rgba(0,180,255,0.05)', borderColor: 'rgba(0,180,255,0.3)' },
                }}
              >
                <Typography sx={{ fontWeight: 600, color: '#E8F0FF' }}>{t.name}</Typography>
                <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8' }}>
                  {t.steps.length} steps · Concurrency: {t.default_concurrency}
                </Typography>
              </Box>
            ))
          )}
        </DialogContent>
        <DialogActions sx={{ p: 2 }}>
          <Button onClick={() => setLoadDialogOpen(false)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
