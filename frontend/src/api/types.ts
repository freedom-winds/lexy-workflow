/**
 * Backend API response types.
 *
 * Keep this file aligned with the Pydantic models on the backend
 * (see `backend/app/api/`). Provider/Model types correspond to
 * `backend/app/schemas/provider.py`.
 */

export interface HealthResponse {
  status: 'ok' | string;
  version: string;
  workspace_dir: string;
  app_name: string;
  environment: string;
}

export interface AppRoot {
  app: string;
  version: string;
  docs: string;
  health: string;
}

export interface ApiError {
  detail: string;
}

// ---------- Provider / Model ----------

export type ProviderType = 'openai_compatible' | 'anthropic_compatible';

export interface ModelCapabilities {
  text?: boolean;
  vision?: boolean;
  tool_calling?: boolean;
  json_mode?: boolean;
  reasoning?: boolean;
  streaming?: boolean;
  image_generation?: boolean;
  audio_generation?: boolean;
  video_generation?: boolean;
}

export interface ModelDefaultParameters {
  temperature?: number;
  top_p?: number;
  max_tokens?: number;
  reasoning_enabled?: boolean;
  reasoning_effort?: 'low' | 'medium' | 'high';
  thinking_budget_tokens?: number;
  [key: string]: unknown;
}

export interface ModelRead {
  id: string;
  provider_id: string;
  name: string;
  display_name: string;
  capabilities: ModelCapabilities;
  default_parameters: ModelDefaultParameters;
  provider_parameter_mapping: Record<string, unknown>;
  is_default: boolean;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface ModelCreate {
  provider_id: string;
  name: string;
  display_name?: string;
  capabilities?: ModelCapabilities;
  default_parameters?: ModelDefaultParameters;
  provider_parameter_mapping?: Record<string, unknown>;
  is_default?: boolean;
  enabled?: boolean;
}

export interface ModelUpdate {
  name?: string;
  display_name?: string;
  capabilities?: ModelCapabilities;
  default_parameters?: ModelDefaultParameters;
  provider_parameter_mapping?: Record<string, unknown>;
  is_default?: boolean;
  enabled?: boolean;
}

export interface ProviderRead {
  id: string;
  name: string;
  type: ProviderType;
  base_url: string;
  api_key_hint: string;
  has_api_key: boolean;
  model_list_endpoint: string;
  default_model: string;
  enabled: boolean;
  timeout_seconds: number;
  max_retries: number;
  extra_headers: Record<string, string>;
  created_at: string;
  updated_at: string;
  models: ModelRead[];
}

export interface ProviderCreate {
  name: string;
  type: ProviderType;
  base_url: string;
  api_key?: string;
  model_list_endpoint?: string;
  default_model?: string;
  enabled?: boolean;
  timeout_seconds?: number;
  max_retries?: number;
  extra_headers?: Record<string, string>;
}

export interface ProviderUpdate {
  name?: string;
  type?: ProviderType;
  base_url?: string;
  /** Empty string clears the stored key, undefined leaves it unchanged. */
  api_key?: string;
  model_list_endpoint?: string;
  default_model?: string;
  enabled?: boolean;
  timeout_seconds?: number;
  max_retries?: number;
  extra_headers?: Record<string, string>;
}

export interface ProviderTestResult {
  ok: boolean;
  detail: string;
  latency_ms: number;
  model_count: number;
}

export interface FetchModelsResult {
  ok: boolean;
  detail: string;
  fetched: number;
  saved: number;
  skipped: number;
  models: ModelRead[];
}

// ---------- Workflow ----------

/**
 * Generic workflow node payload. Concrete node-type validation lives in the
 * execution engine; the canvas treats nodes as opaque JSON objects with a
 * stable id / type / position.
 */
export interface WorkflowNode {
  id: string;
  type: string;
  name?: string;
  description?: string;
  enabled?: boolean;
  position?: { x: number; y: number };
  // Allow arbitrary extra fields used by individual node types.
  [key: string]: unknown;
}

export interface WorkflowEdge {
  id: string;
  source: string;
  target: string;
  source_handle?: string | null;
  target_handle?: string | null;
  [key: string]: unknown;
}

export interface WorkflowSummary {
  id: string;
  name: string;
  description: string;
  version: number;
  enabled: boolean;
  node_count: number;
  edge_count: number;
  created_at: string;
  updated_at: string;
  last_run_status: string | null;
  last_run_at: string | null;
}

export interface WorkflowRead {
  id: string;
  name: string;
  description: string;
  version: number;
  enabled: boolean;
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
  variables: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface WorkflowCreate {
  name: string;
  description?: string;
  nodes?: WorkflowNode[];
  edges?: WorkflowEdge[];
  variables?: Record<string, unknown>;
  enabled?: boolean;
}

export interface WorkflowUpdate {
  name?: string;
  description?: string;
  nodes?: WorkflowNode[];
  edges?: WorkflowEdge[];
  variables?: Record<string, unknown>;
  enabled?: boolean;
}

// ---------- Run / NodeRun ----------

export interface RunSummary {
  id: string;
  workflow_id: string;
  workflow_version: number;
  status: string;
  started_at: string | null;
  ended_at: string | null;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tool_calls: number;
  error: string | null;
  created_at: string;
  node_run_count: number;
}

export interface NodeRunDetail {
  id: string;
  run_id: string;
  node_id: string;
  node_type: string;
  node_name: string;
  status: string;
  started_at: string | null;
  ended_at: string | null;
  duration_ms: number;
  input_data: Record<string, unknown>;
  output_data: Record<string, unknown> | null;
  rendered_prompt: Record<string, unknown> | null;
  model_provider: string;
  model_name: string;
  model_request: Record<string, unknown> | null;
  model_response: Record<string, unknown> | null;
  input_tokens: number;
  output_tokens: number;
  tool_calls: Record<string, unknown>[];
  error: string | null;
  error_stack: string | null;
}

export interface RunDetail {
  id: string;
  workflow_id: string;
  workflow_version: number;
  status: string;
  started_at: string | null;
  ended_at: string | null;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tool_calls: number;
  input_data: Record<string, unknown>;
  error: string | null;
  created_at: string;
  updated_at: string;
  node_runs: NodeRunDetail[];
}

export interface RunLogs {
  run_id: string;
  workflow_id: string;
  workflow_version: number;
  status: string;
  started_at: string | null;
  ended_at: string | null;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tool_calls: number;
  input_data: Record<string, unknown>;
  error: string | null;
  node_runs: Record<string, unknown>[];
}
