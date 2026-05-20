import axios, { AxiosError } from 'axios';
import type {
  FetchModelsResult,
  HealthResponse,
  ModelCreate,
  ModelRead,
  ModelUpdate,
  ProviderCreate,
  ProviderRead,
  ProviderTestResult,
  ProviderUpdate,
  RunDetail,
  RunLogs,
  RunSummary,
  WorkflowCreate,
  WorkflowRead,
  WorkflowSummary,
  WorkflowUpdate,
} from './types';

/**
 * Axios instance shared by every API caller in the app.
 *
 * `baseURL` is `/api` so requests go through Vite's dev proxy in
 * development and through whatever reverse proxy ships in production.
 */
export const api = axios.create({
  baseURL: '/api',
  timeout: 30_000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export class ApiClientError extends Error {
  status: number | null;
  detail: string;

  constructor(message: string, status: number | null, detail: string) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.detail = detail;
  }
}

function toApiError(err: unknown): ApiClientError {
  if (axios.isAxiosError(err)) {
    const ax = err as AxiosError<{ detail?: string }>;
    const status = ax.response?.status ?? null;
    const detail =
      ax.response?.data?.detail ?? ax.message ?? '请求后端失败';
    return new ApiClientError(detail, status, detail);
  }
  if (err instanceof Error) {
    return new ApiClientError(err.message, null, err.message);
  }
  return new ApiClientError('未知错误', null, '未知错误');
}

export async function getHealth(): Promise<HealthResponse> {
  try {
    const { data } = await api.get<HealthResponse>('/health');
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

// ---------- Providers ----------

export async function listProviders(): Promise<ProviderRead[]> {
  try {
    const { data } = await api.get<ProviderRead[]>('/providers');
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function getProvider(id: string): Promise<ProviderRead> {
  try {
    const { data } = await api.get<ProviderRead>(`/providers/${id}`);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function createProvider(
  payload: ProviderCreate,
): Promise<ProviderRead> {
  try {
    const { data } = await api.post<ProviderRead>('/providers', payload);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function updateProvider(
  id: string,
  payload: ProviderUpdate,
): Promise<ProviderRead> {
  try {
    const { data } = await api.put<ProviderRead>(`/providers/${id}`, payload);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function deleteProvider(id: string): Promise<void> {
  try {
    await api.delete(`/providers/${id}`);
  } catch (err) {
    throw toApiError(err);
  }
}

export async function testProvider(id: string): Promise<ProviderTestResult> {
  try {
    const { data } = await api.post<ProviderTestResult>(
      `/providers/${id}/test`,
    );
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function fetchProviderModels(
  id: string,
): Promise<FetchModelsResult> {
  try {
    const { data } = await api.post<FetchModelsResult>(
      `/providers/${id}/fetch-models`,
    );
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

// ---------- Models ----------

export async function listModels(providerId?: string): Promise<ModelRead[]> {
  try {
    const { data } = await api.get<ModelRead[]>('/models', {
      params: providerId ? { provider_id: providerId } : undefined,
    });
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function createModel(payload: ModelCreate): Promise<ModelRead> {
  try {
    const { data } = await api.post<ModelRead>('/models', payload);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function updateModel(
  id: string,
  payload: ModelUpdate,
): Promise<ModelRead> {
  try {
    const { data } = await api.put<ModelRead>(`/models/${id}`, payload);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function deleteModel(id: string): Promise<void> {
  try {
    await api.delete(`/models/${id}`);
  } catch (err) {
    throw toApiError(err);
  }
}

// ---------- Workflows ----------

export async function listWorkflows(): Promise<WorkflowSummary[]> {
  try {
    const { data } = await api.get<WorkflowSummary[]>('/workflows');
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function getWorkflow(id: string): Promise<WorkflowRead> {
  try {
    const { data } = await api.get<WorkflowRead>(`/workflows/${id}`);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function createWorkflow(
  payload: WorkflowCreate,
): Promise<WorkflowRead> {
  try {
    const { data } = await api.post<WorkflowRead>('/workflows', payload);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function updateWorkflow(
  id: string,
  payload: WorkflowUpdate,
): Promise<WorkflowRead> {
  try {
    const { data } = await api.put<WorkflowRead>(`/workflows/${id}`, payload);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function deleteWorkflow(id: string): Promise<void> {
  try {
    await api.delete(`/workflows/${id}`);
  } catch (err) {
    throw toApiError(err);
  }
}

export async function exportWorkflow(id: string): Promise<Record<string, unknown>> {
  try {
    const { data } = await api.get<Record<string, unknown>>(`/workflows/${id}/export`);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function importWorkflow(payload: Record<string, unknown>): Promise<WorkflowRead> {
  try {
    const { data } = await api.post<WorkflowRead>('/workflows/import', payload);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

// ---------- Runs ----------

export async function listRuns(params?: {
  workflow_id?: string;
  status?: string;
  limit?: number;
  offset?: number;
}): Promise<RunSummary[]> {
  try {
    const { data } = await api.get<RunSummary[]>('/runs', { params });
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function getRun(runId: string): Promise<RunDetail> {
  try {
    const { data } = await api.get<RunDetail>(`/runs/${runId}`);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function cancelRun(runId: string): Promise<{ status: string; run_id: string }> {
  try {
    const { data } = await api.post<{ status: string; run_id: string }>(`/runs/${runId}/cancel`);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function retryFailedNode(runId: string): Promise<{ status: string; run_id: string; retry_node_id: string }> {
  try {
    const { data } = await api.post<{ status: string; run_id: string; retry_node_id: string }>(`/runs/${runId}/retry-failed-node`);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}

export async function getRunLogs(runId: string): Promise<RunLogs> {
  try {
    const { data } = await api.get<RunLogs>(`/runs/${runId}/logs`);
    return data;
  } catch (err) {
    throw toApiError(err);
  }
}
