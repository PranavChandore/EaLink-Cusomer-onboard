/**
 * Customer pool vs per-step count resolution — mirrors backend workflow_counts.py
 */

const WAIT = 'WAIT';

export function resolveCustomerPoolCount(source, steps, fallback = 10) {
  const ops = (steps || []).filter((s) => s.type !== WAIT);
  const counts = ops.map((s) => s.count).filter((c) => c != null && c > 0);
  const maxCount = counts.length ? Math.max(...counts) : fallback;

  if (source === 'new') {
    const onboard = ops.find((s) => s.type === 'ONBOARD');
    if (onboard?.count != null) return onboard.count;
  }
  return maxCount;
}

export function buildCountSummary(source, steps, pool) {
  const perStep = {};
  for (const s of steps || []) {
    if (s.type === WAIT) continue;
    if (s.count != null) perStep[s.type] = s.count;
  }
  const differing = Object.fromEntries(
    Object.entries(perStep).filter(([, v]) => v !== pool),
  );
  let reason =
    source === 'new'
      ? `Create ${pool} new customer record(s) for this run`
      : source === 'upload' || source === 'selected'
        ? `Use uploaded/selected list (${pool} UID(s))`
        : `Pull up to ${pool} customer(s) from inventory`;
  if (Object.keys(differing).length) {
    const parts = Object.entries(differing).map(([k, v]) => `${k}=${v}`).join(', ');
    reason += `. Per-step limits (first N in pool): ${parts}`;
  }
  return {
    pool_count: pool,
    source,
    per_step: perStep,
    has_per_step_limits: Object.keys(differing).length > 0,
    reason,
  };
}

/**
 * Normalize workflow from AI/API before loading into builder or launching.
 */
export function normalizeWorkflow(workflow) {
  const wf = { ...workflow };
  const inner = { ...(wf.workflow || {}) };
  const steps = [...(inner.steps || [])];
  const cs = { source: 'new', count: 10, ...(wf.customer_source || {}) };
  const source = cs.source || 'new';

  let pool;
  if ((source === 'upload' || source === 'selected') && cs.uids?.length) {
    pool = cs.uids.length;
  } else {
    const fallback = cs.count || 10;
    pool = resolveCustomerPoolCount(source, steps, fallback);
    if (source !== 'new' && source !== 'upload' && source !== 'selected' && fallback > pool) {
      pool = fallback;
    }
    if (cs.count && cs.count > pool) pool = cs.count;
  }

  cs.count = pool;
  wf.customer_source = cs;
  wf.workflow = { ...inner, steps };
  wf.count_summary = buildCountSummary(source, steps, pool);
  return wf;
}

/**
 * Prepare steps for builder: mark per-step counts that differ from pool
 * so changing customer source won't overwrite intentional limits.
 */
export function prepareStepsForBuilder(steps, poolCount) {
  return steps.map((s) => {
    if (s.type === WAIT) return s;
    const isPerStep = s.count != null && s.count !== poolCount;
    return {
      ...s,
      _countManuallySet: isPerStep || s._countManuallySet || false,
    };
  });
}
