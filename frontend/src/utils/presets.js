// Preset workloads for the Capacity Planner. Each maps to the backend
// WorkloadInput shape so it can be submitted directly.
export const WORKLOAD_PRESETS = {
  Startup: {
    dau: 5_000,
    requests_per_user: 30,
    avg_payload_kb: 3,
    monthly_growth_pct: 15,
    replication_factor: 2,
    retention_days: 30,
  },
  'SaaS Application': {
    dau: 100_000,
    requests_per_user: 50,
    avg_payload_kb: 5,
    monthly_growth_pct: 10,
    replication_factor: 3,
    retention_days: 90,
  },
  'Social Network': {
    dau: 5_000_000,
    requests_per_user: 120,
    avg_payload_kb: 8,
    monthly_growth_pct: 12,
    replication_factor: 3,
    retention_days: 365,
  },
  'E-commerce Platform': {
    dau: 1_000_000,
    requests_per_user: 40,
    avg_payload_kb: 10,
    monthly_growth_pct: 8,
    replication_factor: 3,
    retention_days: 180,
  },
  'Large Enterprise': {
    dau: 250_000,
    requests_per_user: 200,
    avg_payload_kb: 20,
    monthly_growth_pct: 5,
    replication_factor: 3,
    retention_days: 730,
  },
}
