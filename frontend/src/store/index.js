import { create } from 'zustand';
import { normalizeWorkflow, prepareStepsForBuilder } from '../utils/workflowCounts';

// ─── Auth Store ────────────────────────────────────────────────────────────────
export const useAuthStore = create((set) => ({
  token: localStorage.getItem('el_token'),
  isAuthenticated: !!localStorage.getItem('el_token'),
  login: (token) => {
    localStorage.setItem('el_token', token);
    set({ token, isAuthenticated: true });
  },
  logout: () => {
    localStorage.removeItem('el_token');
    set({ token: null, isAuthenticated: false });
  },
}));

// ─── Global UI Store ───────────────────────────────────────────────────────────
const SIDEBAR_KEY = 'el_sidebar_open';
const readSidebarOpen = () => {
  const stored = localStorage.getItem(SIDEBAR_KEY);
  return stored === null ? true : stored === 'true';
};

export const useUIStore = create((set) => ({
  sidebarOpen: readSidebarOpen(),
  toggleSidebar: () => set((s) => {
    const next = !s.sidebarOpen;
    localStorage.setItem(SIDEBAR_KEY, String(next));
    return { sidebarOpen: next };
  }),
  setSidebarOpen: (open) => {
    localStorage.setItem(SIDEBAR_KEY, String(open));
    set({ sidebarOpen: open });
  },
}));

// ─── Execution Store ───────────────────────────────────────────────────────────
export const useExecutionStore = create((set, get) => ({
  executions: [],
  activeExecution: null,
  liveStats: {},
  liveEvents: [],
  liveExecutionId: null,  // tracks which execution the current live data belongs to

  setExecutions: (executions) => set({ executions }),
  setActiveExecution: (ex) => set({ activeExecution: ex }),

  // Live execution event handler — optionally pass executionId to tag the data
  handleEvent: (event, executionId) => {
    if (event && !event.id) {
      event.id = `evt_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;
    }
    const { liveStats, liveEvents, liveExecutionId } = get();
    // If a new executionId is provided and differs, reset live state for this new run
    let newStats = liveExecutionId && executionId && liveExecutionId !== executionId
      ? {}
      : { ...liveStats };

    if (event.type === 'execution.started') {
      newStats.status = 'RUNNING';
      newStats.waiting = false;
      newStats.waitRemaining = null;
      newStats.waitDuration = null;
      newStats.waitDone = false;
      newStats.completedSteps = {};
      newStats.phasesSkipped = null;
      newStats.authToken = null;
      newStats.hanaPolling = false;
      newStats.lastRetry = null;
    } else if (event.type === 'step.started') {
      newStats.waiting = false;
      newStats.hanaPolling = false;
    } else if (event.type === 'hana.polling') {
      newStats.hanaPolling = true;
      newStats.hanaCount = event.count;
      newStats.hanaResolved = event.already_resolved;
    } else if (event.type === 'step.progress') {
      newStats.completed = event.completed;
      newStats.success = event.success;
      newStats.failed = event.failed;
      newStats.avg_ms = event.avg_ms;
      newStats.throughput = event.throughput_per_min;
      newStats.waiting = false;
    } else if (event.type === 'execution.completed') {
      newStats.status = 'COMPLETED';
      newStats.success = event.success;
      newStats.failed = event.failed;
      newStats.waiting = false;
      newStats.hanaPolling = false;
    } else if (event.type === 'execution.aborted') {
      newStats.status = 'ABORTED';
      newStats.success = event.success;
      newStats.failed = event.failed;
      newStats.waiting = false;
      newStats.hanaPolling = false;
    } else if (event.type === 'step.waiting') {
      // Only update stats (feeds the countdown banner) — do NOT add to event list.
      // These fire every second and would cause the 500-row event list to re-render
      // once per second, causing visible UI flicker with 50–200 customers.
      newStats.waiting = event.remaining_seconds > 0;
      newStats.waitDuration = event.duration_seconds;
      newStats.waitRemaining = event.remaining_seconds;
      set({ liveStats: newStats, ...(executionId ? { liveExecutionId: executionId } : {}) });
      return; // ← skip the liveEvents update entirely for tick events
    } else if (event.type === 'step.waiting.done') {
      newStats.waiting = false;
      newStats.waitDone = true;
      newStats.completedSteps = {
        ...(newStats.completedSteps || {}),
        [event.step_index]: { ...event, status: 'COMPLETED' },
      };
    } else if (event.type === 'step.completed') {
      newStats.completedSteps = {
        ...(newStats.completedSteps || {}),
        [event.step_index]: event,
      };
      if (event.step_type === 'WAIT') {
        newStats.waiting = false;
        newStats.waitDone = true;
      }
    } else if (event.type === 'step.retry') {
      newStats.lastRetry = event;
    } else if (event.type === 'auth.token') {
      newStats.authToken = event;
    } else if (event.type === 'phases.skipped') {
      newStats.phasesSkipped = event;
      newStats.waiting = false;
    }

    const updatedEvents = liveExecutionId && executionId && liveExecutionId !== executionId
      ? [event]  // fresh start for new execution
      : [event, ...liveEvents].slice(0, 500);

    set({
      liveStats: newStats,
      liveEvents: updatedEvents,
      ...(executionId ? { liveExecutionId: executionId } : {}),
    });
  },

  clearLive: () => set({ liveStats: {}, liveEvents: [], liveExecutionId: null }),
}));

// ─── Workflow Builder Store ────────────────────────────────────────────────────
export const useWorkflowStore = create((set, get) => ({
  steps: [],
  workflowName: 'My Workflow',
  environment: 'QAS',
  concurrency: 200,
  customerSource: { source: 'new', count: 10 },

  setWorkflowName: (name) => set({ workflowName: name }),
  setEnvironment: (env) => set({ environment: env }),
  setConcurrency: (n) => set({ concurrency: n }),
  setCustomerSource: (cs) => set((s) => {
    const prevCount = s.customerSource.count;
    // Only auto-sync steps whose count still matches the previous source count
    // (i.e. was never manually customized). This prevents amount/count bleed-over.
    const updatedSteps = s.steps.map(step => {
      if (step.type === 'WAIT') return step;
      if (step._countManuallySet) return step; // user explicitly changed this step's count
      if (step.count === prevCount || step.count == null) {
        return { ...step, count: cs.count };
      }
      return step; // count differs from source — treat as manually set
    });
    return {
      customerSource: cs,
      steps: updatedSteps,
    };
  }),

  addStep: (step) => set((s) => ({
    steps: [...s.steps, {
      id: `step_${Date.now()}`,
      type: step.type,
      label: step.label || step.type,
      count: step.count || 10,
      amount: step.amount || 60000,
      duration_seconds: step.duration_seconds || 300,
      payload_overrides: step.payload_overrides || {},
      use_hana_contract: step.use_hana_contract !== false,
      use_full_payload: step.use_full_payload || false,
      full_payload_template: step.full_payload_template || null,
      ...step,
    }],
  })),

  removeStep: (id) => set((s) => ({ steps: s.steps.filter((st) => st.id !== id) })),

  updateStep: (id, updates) => set((s) => ({
    steps: s.steps.map((st) => {
      if (st.id !== id) return st;
      const merged = { ...st, ...updates };
      if ('count' in updates) merged._countManuallySet = true;
      return merged;
    }),
  })),

  reorderSteps: (steps) => set({ steps }),

  loadTemplate: (template) => {
    const normalized = normalizeWorkflow({
      environment: template.environment || 'QAS',
      customer_source: template.customer_source || { source: 'new', count: 10 },
      workflow: { steps: template.steps || [] },
      concurrency: template.default_concurrency || 50,
    });
    const poolCount = normalized.customer_source.count;
    const source = normalized.customer_source.source || 'new';
    const rawSteps = normalized.workflow?.steps || [];
    const steps = prepareStepsForBuilder(
      rawSteps.map((s, i) => ({
        id: s.id?.startsWith('step_') ? s.id : `step_${Date.now()}_${i}`,
        type: s.type,
        label: s.label || s.type,
        count: s.count ?? poolCount,
        amount: s.amount ?? 60000,
        duration_seconds: s.duration_seconds ?? 300,
        payload_overrides: s.payload_overrides || {},
        use_hana_contract: s.use_hana_contract !== false,
        use_full_payload: s.use_full_payload || false,
        full_payload_template: s.full_payload_template || null,
        ...s,
      })),
      poolCount,
    );
    return set({
      steps,
      workflowName: template.name,
      concurrency: template.default_concurrency || normalized.concurrency || 50,
      environment: normalized.environment || 'QAS',
      customerSource: { ...normalized.customer_source, count: poolCount, source },
    });
  },


  clearWorkflow: () => set({ steps: [], workflowName: 'My Workflow' }),

  loadPlanRenewTemplate: () => set({
    workflowName: 'Plan Renew Only',
    environment: 'QAS',
    concurrency: 15,
    customerSource: { source: 'existing', filter_status: 'ACTIVE', count: 100 },
    steps: [
      {
        id: `step_${Date.now()}_wait`,
        type: 'WAIT',
        label: 'WAIT',
        count: 0,
        duration_seconds: 120,
        payload_overrides: {},
        use_hana_contract: true,
      },
      {
        id: `step_${Date.now()}_renew`,
        type: 'PLAN_RENEW',
        label: 'PLAN_RENEW',
        count: 100,
        amount: 60000,
        payload_overrides: {},
        use_hana_contract: true,
      },
    ],
  }),

  getWorkflowPayload: () => {
    const { steps, workflowName, environment, concurrency, customerSource } = get();
    return {
      name: workflowName,
      environment,
      concurrency,
      customer_source: customerSource,
      workflow: { steps, name: workflowName },
    };
  },
}));
