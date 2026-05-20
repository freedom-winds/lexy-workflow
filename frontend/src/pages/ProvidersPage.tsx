import { Fragment, useCallback, useEffect, useMemo, useState } from 'react';
import {
  createProvider,
  deleteProvider,
  listProviders,
  testProvider,
  updateProvider,
} from '../api/client';
import type {
  ProviderCreate,
  ProviderRead,
  ProviderType,
  ProviderUpdate,
} from '../api/types';
import ProviderModelsPanel from '../components/ProviderModelsPanel';

const PROVIDER_TYPE_LABELS: Record<ProviderType, string> = {
  openai_compatible: 'OpenAI Compatible',
  anthropic_compatible: 'Anthropic Compatible',
};

interface FormState {
  name: string;
  type: ProviderType;
  base_url: string;
  api_key: string;
  default_model: string;
  model_list_endpoint: string;
  enabled: boolean;
  timeout_seconds: number;
  max_retries: number;
}

const EMPTY_FORM: FormState = {
  name: '',
  type: 'openai_compatible',
  base_url: '',
  api_key: '',
  default_model: '',
  model_list_endpoint: '',
  enabled: true,
  timeout_seconds: 120,
  max_retries: 2,
};

function providerToForm(p: ProviderRead): FormState {
  return {
    name: p.name,
    type: p.type,
    base_url: p.base_url,
    api_key: '',
    default_model: p.default_model,
    model_list_endpoint: p.model_list_endpoint,
    enabled: p.enabled,
    timeout_seconds: p.timeout_seconds,
    max_retries: p.max_retries,
  };
}

export default function ProvidersPage() {
  const [providers, setProviders] = useState<ProviderRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editorOpen, setEditorOpen] = useState(false);
  const [editorMode, setEditorMode] = useState<'create' | 'edit'>('create');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [testStatus, setTestStatus] = useState<
    Record<string, { ok: boolean; detail: string } | undefined>
  >({});
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listProviders();
      setProviders(data);
    } catch (err) {
      const msg = err instanceof Error ? err.message : '加载失败';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const editingProvider = useMemo(
    () => providers.find((p) => p.id === editingId) ?? null,
    [providers, editingId],
  );

  const openCreate = () => {
    setEditorMode('create');
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setEditorOpen(true);
  };

  const openEdit = (provider: ProviderRead) => {
    setEditorMode('edit');
    setEditingId(provider.id);
    setForm(providerToForm(provider));
    setFormError(null);
    setEditorOpen(true);
  };

  const closeEditor = () => {
    if (submitting) return;
    setEditorOpen(false);
  };

  const submit = async () => {
    setFormError(null);
    if (!form.name.trim()) {
      setFormError('请填写名称');
      return;
    }
    if (!form.base_url.trim()) {
      setFormError('请填写 base_url');
      return;
    }
    if (
      !form.base_url.startsWith('http://') &&
      !form.base_url.startsWith('https://')
    ) {
      setFormError('base_url 必须以 http:// 或 https:// 开头');
      return;
    }
    setSubmitting(true);
    try {
      if (editorMode === 'create') {
        const payload: ProviderCreate = {
          name: form.name.trim(),
          type: form.type,
          base_url: form.base_url.trim(),
          api_key: form.api_key,
          default_model: form.default_model.trim(),
          model_list_endpoint: form.model_list_endpoint.trim(),
          enabled: form.enabled,
          timeout_seconds: form.timeout_seconds,
          max_retries: form.max_retries,
        };
        await createProvider(payload);
      } else if (editingId) {
        const payload: ProviderUpdate = {
          name: form.name.trim(),
          type: form.type,
          base_url: form.base_url.trim(),
          default_model: form.default_model.trim(),
          model_list_endpoint: form.model_list_endpoint.trim(),
          enabled: form.enabled,
          timeout_seconds: form.timeout_seconds,
          max_retries: form.max_retries,
        };
        // Only send api_key when the user typed something. Empty string means
        // "clear the stored key" so we leave it undefined to keep it.
        if (form.api_key.length > 0) {
          payload.api_key = form.api_key;
        }
        await updateProvider(editingId, payload);
      }
      setEditorOpen(false);
      await refresh();
    } catch (err) {
      const msg = err instanceof Error ? err.message : '保存失败';
      setFormError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const remove = async (provider: ProviderRead) => {
    const ok = window.confirm(
      `确定要删除 Provider "${provider.name}"? 它关联的模型也会一起被删除。`,
    );
    if (!ok) return;
    try {
      await deleteProvider(provider.id);
      await refresh();
    } catch (err) {
      const msg = err instanceof Error ? err.message : '删除失败';
      setError(msg);
    }
  };

  const runTest = async (provider: ProviderRead) => {
    setTestStatus((prev) => ({ ...prev, [provider.id]: undefined }));
    try {
      const result = await testProvider(provider.id);
      setTestStatus((prev) => ({
        ...prev,
        [provider.id]: { ok: result.ok, detail: result.detail },
      }));
    } catch (err) {
      const msg = err instanceof Error ? err.message : '测试失败';
      setTestStatus((prev) => ({
        ...prev,
        [provider.id]: { ok: false, detail: msg },
      }));
    }
  };

  return (
    <div className="h-full overflow-y-auto p-8">
      <div className="mx-auto max-w-6xl">
        <div className="flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-semibold">Provider 配置</h1>
            <p className="mt-1 text-sm text-slate-500">
              添加 OpenAI Compatible 或 Anthropic Compatible 服务，API Key 会以 Fernet 加密保存。
            </p>
          </div>
          <button
            type="button"
            onClick={openCreate}
            className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-brand-dark"
          >
            新建 Provider
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="mt-6 overflow-hidden rounded-lg border bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">名称</th>
                <th className="px-4 py-3">类型</th>
                <th className="px-4 py-3">Base URL</th>
                <th className="px-4 py-3">API Key</th>
                <th className="px-4 py-3">模型数</th>
                <th className="px-4 py-3">状态</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    加载中…
                  </td>
                </tr>
              )}
              {!loading && providers.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    还没有 Provider。点击右上角「新建 Provider」开始配置。
                  </td>
                </tr>
              )}
              {!loading &&
                providers.map((p) => {
                  const test = testStatus[p.id];
                  const isOpen = Boolean(expanded[p.id]);
                  return (
                    <Fragment key={p.id}>
                    <tr className="hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-800">{p.name}</div>
                        <div className="text-xs text-slate-400">{p.id}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        {PROVIDER_TYPE_LABELS[p.type]}
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
                          {p.base_url}
                        </code>
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        {p.has_api_key ? (
                          <code className="text-xs">{p.api_key_hint || '已设置'}</code>
                        ) : (
                          <span className="text-xs text-slate-400">未设置</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-600">{p.models.length}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs ${
                            p.enabled
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-slate-100 text-slate-500'
                          }`}
                        >
                          {p.enabled ? '已启用' : '已禁用'}
                        </span>
                        {test && (
                          <div
                            className={`mt-1 text-xs ${
                              test.ok ? 'text-emerald-600' : 'text-red-600'
                            }`}
                          >
                            {test.ok ? '连通' : '失败'}: {test.detail}
                          </div>
                        )}
                      </td>
                      <td className="space-x-2 whitespace-nowrap px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() =>
                            setExpanded((prev) => ({
                              ...prev,
                              [p.id]: !prev[p.id],
                            }))
                          }
                          className="rounded border px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
                        >
                          {isOpen ? '收起模型' : '查看模型'}
                        </button>
                        <button
                          type="button"
                          onClick={() => runTest(p)}
                          className="rounded border px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
                        >
                          测试
                        </button>
                        <button
                          type="button"
                          onClick={() => openEdit(p)}
                          className="rounded border px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
                        >
                          编辑
                        </button>
                        <button
                          type="button"
                          onClick={() => remove(p)}
                          className="rounded border border-red-200 px-2 py-1 text-xs text-red-600 hover:bg-red-50"
                        >
                          删除
                        </button>
                      </td>
                    </tr>
                    {isOpen && (
                      <tr className="bg-slate-50/40">
                        <td colSpan={7} className="px-4 py-3">
                          <ProviderModelsPanel
                            providerId={p.id}
                            models={p.models}
                            onChanged={refresh}
                          />
                        </td>
                      </tr>
                    )}
                    </Fragment>
                  );
                })}
            </tbody>
          </table>
        </div>
      </div>

      {editorOpen && (
        <div className="fixed inset-0 z-30 flex items-center justify-center bg-slate-900/40 px-4">
          <div className="w-full max-w-2xl rounded-lg bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">
                {editorMode === 'create' ? '新建 Provider' : `编辑 Provider · ${editingProvider?.name ?? ''}`}
              </h2>
              <button
                type="button"
                onClick={closeEditor}
                className="text-slate-400 hover:text-slate-600"
                aria-label="关闭"
              >
                ×
              </button>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-4">
              <Field label="名称" required>
                <input
                  type="text"
                  className="input"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="例如 OpenAI"
                />
              </Field>
              <Field label="类型" required>
                <select
                  className="input"
                  value={form.type}
                  onChange={(e) =>
                    setForm({ ...form, type: e.target.value as ProviderType })
                  }
                >
                  <option value="openai_compatible">OpenAI Compatible</option>
                  <option value="anthropic_compatible">Anthropic Compatible</option>
                </select>
              </Field>
              <Field label="Base URL" required className="col-span-2">
                <input
                  type="text"
                  className="input"
                  value={form.base_url}
                  onChange={(e) => setForm({ ...form, base_url: e.target.value })}
                  placeholder="https://api.openai.com/v1"
                />
              </Field>
              <Field
                label={
                  editorMode === 'edit'
                    ? `API Key（留空则保留，输入新值会覆盖）`
                    : 'API Key'
                }
                className="col-span-2"
              >
                <input
                  type="password"
                  className="input"
                  value={form.api_key}
                  onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                  placeholder={
                    editorMode === 'edit' && editingProvider?.has_api_key
                      ? editingProvider.api_key_hint || '已设置（保密）'
                      : 'sk-...'
                  }
                  autoComplete="off"
                />
              </Field>
              <Field label="默认模型">
                <input
                  type="text"
                  className="input"
                  value={form.default_model}
                  onChange={(e) =>
                    setForm({ ...form, default_model: e.target.value })
                  }
                  placeholder="gpt-4o-mini"
                />
              </Field>
              <Field label="模型列表接口">
                <input
                  type="text"
                  className="input"
                  value={form.model_list_endpoint}
                  onChange={(e) =>
                    setForm({ ...form, model_list_endpoint: e.target.value })
                  }
                  placeholder="留空则使用类型默认值"
                />
              </Field>
              <Field label="超时（秒）">
                <input
                  type="number"
                  min={1}
                  max={3600}
                  className="input"
                  value={form.timeout_seconds}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      timeout_seconds: Number(e.target.value) || 120,
                    })
                  }
                />
              </Field>
              <Field label="最大重试">
                <input
                  type="number"
                  min={0}
                  max={10}
                  className="input"
                  value={form.max_retries}
                  onChange={(e) =>
                    setForm({ ...form, max_retries: Number(e.target.value) || 0 })
                  }
                />
              </Field>
              <Field label="启用">
                <label className="flex items-center gap-2 text-sm text-slate-600">
                  <input
                    type="checkbox"
                    checked={form.enabled}
                    onChange={(e) =>
                      setForm({ ...form, enabled: e.target.checked })
                    }
                  />
                  启用此 Provider
                </label>
              </Field>
            </div>

            {formError && (
              <div className="mt-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {formError}
              </div>
            )}

            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={closeEditor}
                disabled={submitting}
                className="rounded-md border px-4 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-50"
              >
                取消
              </button>
              <button
                type="button"
                onClick={submit}
                disabled={submitting}
                className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand-dark disabled:opacity-50"
              >
                {submitting ? '保存中…' : '保存'}
              </button>
            </div>
          </div>
        </div>
      )}

      <style>{`
        .input {
          width: 100%;
          border: 1px solid rgb(203 213 225);
          border-radius: 6px;
          padding: 6px 10px;
          font-size: 14px;
          background: white;
        }
        .input:focus {
          outline: 2px solid rgb(59 130 246 / 0.4);
          border-color: rgb(59 130 246);
        }
      `}</style>
    </div>
  );
}

function Field({
  label,
  required,
  className = '',
  children,
}: {
  label: string;
  required?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1 block text-xs font-medium text-slate-600">
        {label}
        {required && <span className="ml-0.5 text-red-500">*</span>}
      </span>
      {children}
    </label>
  );
}
