import { useState, useEffect, useCallback, useRef } from 'react';
import {
  Box, Card, CardContent, Typography, Button, TextField, FormControl,
  InputLabel, Select, MenuItem, Chip, CircularProgress, Alert, Tabs, Tab,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Paper,
  IconButton, Tooltip, Divider, ToggleButton, ToggleButtonGroup,
} from '@mui/material';
import {
  Search, AccountTree, Refresh, ContentCopy, FilterList,
  TableChart, CheckCircle, Error as ErrorIcon,
} from '@mui/icons-material';
import toast from 'react-hot-toast';

import { dataExplorerApi } from '../services/api';

// ── Column value renderer ────────────────────────────────────────────────────
function CellValue({ value, colName }) {
  const isId = ['CUST_ID', 'CON_ID', 'VTREF', 'CONTRACT_ID', 'CONTRACTOR_ID', 'TECH_RES_ID'].includes((colName || '').toUpperCase());
  const isStatus = colName?.toUpperCase() === 'STATUS';
  const isDate = colName?.toUpperCase().includes('DATE') || colName?.toUpperCase().includes('_TS') || colName?.toUpperCase() === 'CREATE_DT';
  const isAmt = colName?.toUpperCase().includes('AMT') || colName?.toUpperCase().includes('AMOUNT') || colName?.toUpperCase() === 'AMT';

  if (value === null || value === undefined || value === '') {
    return <span style={{ color: '#4A5568', fontSize: 11 }}>—</span>;
  }

  const str = String(value);

  if (isId) return <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 11, color: '#81C784' }}>{str}</span>;
  if (isStatus) {
    const color = str === 'S' || str === '1' || str?.toLowerCase() === 'success' ? '#00D68F'
               : str === 'E' || str === 'F' ? '#FF4D6D' : '#FFAA00';
    return <span style={{ color, fontWeight: 700, fontSize: 11 }}>{str}</span>;
  }
  if (isAmt) return <span style={{ color: '#4FC3F7', fontFamily: 'monospace', fontSize: 11 }}>{str}</span>;
  return <span style={{ fontSize: 12, color: '#C8D6EE', wordBreak: 'break-word' }}>{str}</span>;
}

// ── Inline data table ────────────────────────────────────────────────────────
function DataTable({ data, columns, maxRows = 200, label, error }) {
  const displayCols = columns?.length > 0 ? columns : (data?.[0] ? Object.keys(data[0]) : []);
  const displayData = data?.slice(0, maxRows) || [];

  if (error) {
    return (
      <Alert severity="error" sx={{ mt: 1, fontSize: '0.78rem' }}>
        <strong>Query Error:</strong> {error}
      </Alert>
    );
  }

  if (!displayData.length) {
    return (
      <Box sx={{ textAlign: 'center', py: 3, color: '#4A5568', fontSize: '0.82rem' }}>
        No records found
      </Box>
    );
  }

  return (
    <Box>
      {label && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
          <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8', fontWeight: 600 }}>{label}</Typography>
          <Chip label={`${data.length} rows`} size="small" sx={{ height: 18, fontSize: '0.62rem', bgcolor: 'rgba(0,180,255,0.1)', color: '#00B4FF' }} />
        </Box>
      )}
      <TableContainer component={Paper} sx={{ maxHeight: 340, bgcolor: 'rgba(0,0,0,0.25)', border: '1px solid rgba(0,180,255,0.1)' }}>
        <Table stickyHeader size="small">
          <TableHead>
            <TableRow>
              {displayCols.map((col) => (
                <TableCell
                  key={col}
                  sx={{
                    bgcolor: '#0B1628', color: '#7A8BA8', fontSize: '0.65rem',
                    fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em',
                    whiteSpace: 'nowrap', py: 0.8, px: 1,
                    borderBottom: '1px solid rgba(0,180,255,0.12)',
                  }}
                >
                  {col}
                </TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {displayData.map((row, i) => (
              <TableRow
                key={i}
                sx={{
                  '&:hover': { bgcolor: 'rgba(0,180,255,0.04)' },
                  '&:nth-of-type(odd)': { bgcolor: 'rgba(0,0,0,0.1)' },
                }}
              >
                {displayCols.map((col) => (
                  <TableCell
                    key={col}
                    sx={{
                      py: 0.5, px: 1, borderBottom: '1px solid rgba(0,180,255,0.04)',
                      maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis',
                    }}
                  >
                    <CellValue value={row[col]} colName={col} />
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  );
}

// ── Chain Search Result Block ────────────────────────────────────────────────
function ChainResult({ result }) {
  const [tab, setTab] = useState(0);
  if (!result) return null;

  const sections = [
    { key: 'event_raw', label: 'Event Raw (ZEL_EVENT_RAW)' },
    { key: 'orders', label: 'Orders (ZEL_ORDERS)' },
    { key: 'cs_master', label: 'CS Master (ZEL_CS_MASTER)' },
  ];

  return (
    <Box>
      {/* Header info */}
      <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap', mb: 2, alignItems: 'center' }}>
        <Chip
          label={`Search: ${result.search_by?.toUpperCase()} = ${result.input_val}`}
          sx={{ bgcolor: 'rgba(0,180,255,0.12)', color: '#00B4FF', fontWeight: 700, fontSize: '0.72rem' }}
        />
        {result.con_id && (
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
            <Typography sx={{ fontSize: '0.75rem', color: '#7A8BA8' }}>Resolved CON_ID:</Typography>
            <Chip
              label={result.con_id}
              onClick={() => { navigator.clipboard.writeText(result.con_id); toast.success('Copied CON_ID!'); }}
              sx={{ bgcolor: 'rgba(206,147,216,0.15)', color: '#CE93D8', fontFamily: 'monospace', fontSize: '0.7rem', cursor: 'pointer' }}
            />
            {result.con_id_conflict && (
              <Chip label="⚠ Multiple CON_IDs" size="small" sx={{ bgcolor: 'rgba(255,170,0,0.15)', color: '#FFAA00', fontSize: '0.65rem' }} />
            )}
            {result.majority_pct && (
              <Typography sx={{ fontSize: '0.68rem', color: '#7A8BA8' }}>({result.majority_pct}% majority)</Typography>
            )}
          </Box>
        )}
        {result.all_con_ids?.length > 1 && (
          <Box sx={{ display: 'flex', gap: 0.5 }}>
            {result.all_con_ids.map((id) => (
              <Chip
                key={id}
                label={id}
                size="small"
                onClick={() => { navigator.clipboard.writeText(id); toast.success('Copied!'); }}
                sx={{ bgcolor: 'rgba(0,0,0,0.2)', color: '#7A8BA8', fontFamily: 'monospace', fontSize: '0.65rem', cursor: 'pointer' }}
              />
            ))}
          </Box>
        )}
      </Box>

      {/* Section tabs */}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: '1px solid rgba(0,180,255,0.1)' }}>
        {sections.map((s, i) => {
          const sec = result[s.key];
          return (
            <Tab
              key={s.key}
              label={`${s.label} (${sec?.count ?? sec?.data?.length ?? 0})`}
              sx={{ fontSize: '0.75rem', minWidth: 0 }}
            />
          );
        })}
      </Tabs>

      {sections.map((s, i) => {
        if (tab !== i) return null;
        const sec = result[s.key];
        return (
          <DataTable
            key={s.key}
            data={sec?.data}
            columns={sec?.columns}
            error={sec?.error}
          />
        );
      })}
    </Box>
  );
}

// ── Main Page ────────────────────────────────────────────────────────────────
export default function DataExplorerPage() {
  const [tables, setTables] = useState([]);
  const [hanaAvailable, setHanaAvailable] = useState(true);
  const [environment, setEnvironment] = useState('QAS');
  const [mode, setMode] = useState('chain'); // 'chain' | 'single'
  const [loading, setLoading] = useState(false);

  // Chain search state
  const [chainSearchBy, setChainSearchBy] = useState('cust_id');
  const [chainInput, setChainInput] = useState('');
  const [chainResult, setChainResult] = useState(null);

  // Single table state
  const [selectedTable, setSelectedTable] = useState('ZEL_EVENT_RAW');
  const [tableColumns, setTableColumns] = useState([]);
  const [searchCol, setSearchCol] = useState('CUST_ID');
  const [searchTerm, setSearchTerm] = useState('');
  const [exactMatch, setExactMatch] = useState(true);
  const [tableResult, setTableResult] = useState(null);

  // Load tables metadata
  useEffect(() => {
    dataExplorerApi.tables(environment)
      .then((res) => {
        const r = res.data;
        setTables(r.tables || []);
        setHanaAvailable(r.hana_available !== false);
      })
      .catch(() => setHanaAvailable(false));
  }, [environment]);

  // Load columns when table changes
  useEffect(() => {
    if (!selectedTable) return;
    dataExplorerApi.columns(selectedTable)
      .then((res) => {
        const r = res.data;
        setTableColumns(r.columns || []);
        if (r.columns?.length > 0) setSearchCol(r.columns[0]);
      })
      .catch(() => {});
  }, [selectedTable]);

  const handleChainSearch = async () => {
    if (!chainInput.trim()) { toast.error('Enter a CUST_ID or CON_ID to search'); return; }
    setLoading(true);
    try {
      const res = await dataExplorerApi.chainSearch(
        { search_by: chainSearchBy, input_val: chainInput.trim(), limit: 100 },
        environment
      );
      setChainResult(res.data);
    } catch (e) {
      const msg = e.response?.data?.detail || e.message;
      toast.error(`Search failed: ${msg}`);
    } finally {
      setLoading(false);
    }
  };

  const handleSingleSearch = async () => {
    if (!searchTerm.trim()) { toast.error('Enter a search term'); return; }
    setLoading(true);
    try {
      const res = await dataExplorerApi.search(
        {
          table_name: selectedTable,
          column_name: searchCol,
          search_term: searchTerm.trim(),
          exact_match: exactMatch,
          limit: 200,
        },
        environment
      );
      setTableResult(res.data);
    } catch (e) {
      const msg = e.response?.data?.detail || e.message;
      toast.error(`Search failed: ${msg}`);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      mode === 'chain' ? handleChainSearch() : handleSingleSearch();
    }
  };

  return (
    <Box className="animate-fade-in">
      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 3 }}>
        <Box>
          <Typography variant="h5" fontWeight={800}>Data Explorer</Typography>
          <Typography sx={{ color: '#7A8BA8', fontSize: '0.82rem', mt: 0.3 }}>
            Query HANA tables directly — search by CUST_ID, CON_ID, or any column
          </Typography>
        </Box>
        <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'center' }}>
          <FormControl size="small" sx={{ minWidth: 100 }}>
            <InputLabel>Environment</InputLabel>
            <Select value={environment} label="Environment" onChange={(e) => setEnvironment(e.target.value)}>
              <MenuItem value="DEV">DEV</MenuItem>
              <MenuItem value="QAS">QAS</MenuItem>
              <MenuItem value="PROD">PROD</MenuItem>
            </Select>
          </FormControl>
          <Chip
            label={hanaAvailable ? 'HANA Connected' : 'HANA Offline'}
            size="small"
            icon={hanaAvailable ? <CheckCircle sx={{ fontSize: 14 }} /> : <ErrorIcon sx={{ fontSize: 14 }} />}
            sx={{
              bgcolor: hanaAvailable ? 'rgba(0,214,143,0.12)' : 'rgba(255,77,109,0.12)',
              color: hanaAvailable ? '#00D68F' : '#FF4D6D',
              fontWeight: 700,
            }}
          />
        </Box>
      </Box>

      {!hanaAvailable && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          HANA is not available in this environment. Install <code>hdbcli</code> and configure connection settings in <code>config.py</code>.
        </Alert>
      )}

      {/* Mode toggle */}
      <Box sx={{ mb: 2, display: 'flex', alignItems: 'center', gap: 2 }}>
        <ToggleButtonGroup
          value={mode}
          exclusive
          onChange={(_, v) => v && setMode(v)}
          size="small"
          sx={{ bgcolor: 'rgba(0,0,0,0.2)', borderRadius: '10px' }}
        >
          <ToggleButton value="chain" sx={{ px: 2, fontSize: '0.78rem', fontWeight: 600 }}>
            <AccountTree sx={{ mr: 0.5, fontSize: 16 }} /> Chain Search
          </ToggleButton>
          <ToggleButton value="single" sx={{ px: 2, fontSize: '0.78rem', fontWeight: 600 }}>
            <TableChart sx={{ mr: 0.5, fontSize: 16 }} /> Single Table
          </ToggleButton>
        </ToggleButtonGroup>
        <Typography sx={{ fontSize: '0.75rem', color: '#4A5568' }}>
          {mode === 'chain'
            ? 'Chain search correlates CUST_ID across EVENT_RAW → ORDERS → CS_MASTER automatically'
            : 'Search any single HANA table by column value'}
        </Typography>
      </Box>

      {/* ── CHAIN SEARCH ── */}
      {mode === 'chain' && (
        <Card sx={{ mb: 2 }}>
          <CardContent sx={{ p: 2.5 }}>
            <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 2, display: 'block' }}>
              Chain Search — correlates across multiple tables
            </Typography>
            <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', alignItems: 'flex-end' }}>
              <ToggleButtonGroup
                value={chainSearchBy}
                exclusive
                onChange={(_, v) => v && setChainSearchBy(v)}
                size="small"
              >
                <ToggleButton value="cust_id" sx={{ px: 1.5, fontSize: '0.72rem' }}>CUST_ID</ToggleButton>
                <ToggleButton value="con_id" sx={{ px: 1.5, fontSize: '0.72rem' }}>CON_ID</ToggleButton>
              </ToggleButtonGroup>
              <TextField
                label={chainSearchBy === 'cust_id' ? 'Customer ID (CUST_ID)' : 'Contract ID (CON_ID)'}
                placeholder={chainSearchBy === 'cust_id' ? 'e.g. 1234567890 or raw UID' : 'e.g. 00000000001234567890'}
                value={chainInput}
                onChange={(e) => setChainInput(e.target.value)}
                onKeyDown={handleKeyDown}
                size="small"
                sx={{ minWidth: 280 }}
                helperText="IDs will be auto-padded to SAP format"
              />
              <Button
                variant="contained"
                startIcon={loading ? <CircularProgress size={16} sx={{ color: '#fff' }} /> : <Search />}
                onClick={handleChainSearch}
                disabled={loading}
                sx={{ bgcolor: '#00B4FF', '&:hover': { opacity: 0.9 }, px: 3 }}
              >
                {loading ? 'Searching...' : 'Search'}
              </Button>
              {chainResult && (
                <Button
                  size="small" variant="text"
                  onClick={() => setChainResult(null)}
                  sx={{ color: '#7A8BA8' }}
                >
                  Clear
                </Button>
              )}
            </Box>
          </CardContent>
        </Card>
      )}

      {/* ── SINGLE TABLE SEARCH ── */}
      {mode === 'single' && (
        <Card sx={{ mb: 2 }}>
          <CardContent sx={{ p: 2.5 }}>
            <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 2, display: 'block' }}>
              Single Table Search
            </Typography>
            <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap', alignItems: 'flex-end' }}>
              <FormControl size="small" sx={{ minWidth: 180 }}>
                <InputLabel>Table</InputLabel>
                <Select value={selectedTable} label="Table" onChange={(e) => { setSelectedTable(e.target.value); setTableResult(null); }}>
                  {tables.map((t) => (
                    <MenuItem key={t.table} value={t.table}>
                      {t.table}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <FormControl size="small" sx={{ minWidth: 160 }}>
                <InputLabel>Search Column</InputLabel>
                <Select value={searchCol} label="Search Column" onChange={(e) => setSearchCol(e.target.value)}>
                  {tableColumns.map((col) => (
                    <MenuItem key={col} value={col}>
                      {col}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <TextField
                label="Search Value"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                onKeyDown={handleKeyDown}
                size="small"
                sx={{ minWidth: 200 }}
              />
              <FormControl size="small" sx={{ minWidth: 120 }}>
                <InputLabel>Match Type</InputLabel>
                <Select value={exactMatch ? 'exact' : 'contains'} label="Match Type" onChange={(e) => setExactMatch(e.target.value === 'exact')}>
                  <MenuItem value="exact">Exact</MenuItem>
                  <MenuItem value="contains">Contains</MenuItem>
                </Select>
              </FormControl>
              <Button
                variant="contained"
                startIcon={loading ? <CircularProgress size={16} sx={{ color: '#fff' }} /> : <Search />}
                onClick={handleSingleSearch}
                disabled={loading}
                sx={{ bgcolor: '#00B4FF', '&:hover': { opacity: 0.9 }, px: 3 }}
              >
                {loading ? 'Searching...' : 'Search'}
              </Button>
            </Box>
          </CardContent>
        </Card>
      )}

      {/* ── RESULTS ── */}
      {mode === 'chain' && chainResult && (
        <Card>
          <CardContent sx={{ p: 2.5 }}>
            <ChainResult result={chainResult} />
          </CardContent>
        </Card>
      )}

      {mode === 'single' && tableResult && (
        <Card>
          <CardContent sx={{ p: 2.5 }}>
            <DataTable
              data={tableResult.data}
              columns={tableResult.columns}
              label={`${tableResult.table} — ${tableResult.count} results`}
            />
          </CardContent>
        </Card>
      )}

      {/* ── Available tables list ── */}
      {!chainResult && !tableResult && (
        <Card sx={{ mt: 2 }}>
          <CardContent sx={{ p: 2.5 }}>
            <Typography variant="overline" sx={{ color: '#7A8BA8', mb: 2, display: 'block' }}>
              Available HANA Tables
            </Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
              {tables.map((t) => (
                <Box
                  key={t.table}
                  onClick={() => { setSelectedTable(t.table); setMode('single'); }}
                  sx={{
                    px: 2, py: 1, borderRadius: '10px', cursor: 'pointer',
                    border: '1px solid rgba(0,180,255,0.15)',
                    bgcolor: 'rgba(0,180,255,0.04)',
                    '&:hover': { borderColor: '#00B4FF', bgcolor: 'rgba(0,180,255,0.08)' },
                    transition: 'all 0.15s',
                  }}
                >
                  <Typography sx={{ fontSize: '0.78rem', fontWeight: 700, color: '#E8F0FF' }}>{t.table}</Typography>
                  <Typography sx={{ fontSize: '0.65rem', color: '#7A8BA8' }}>{t.columns.length} columns</Typography>
                </Box>
              ))}
            </Box>
          </CardContent>
        </Card>
      )}
    </Box>
  );
}
