import { useState } from 'react';
import {
  createModel,
  deleteModel,
  fetchProviderModels,
  updateModel,
} from '../api/client';
import type { ModelCapabilities, ModelRead } from '../api/types';

const CAPABILITY_LABELS: Record<keyof ModelCapabilities, string> = {
  text: '文本',
  vision: '视觉',
  tool_calling: '工具',
  json_mode: 'JSON',
  reasoning: '推理',
  streaming: '流式',
  image_generation: '图像',
  audio_generation: '语音',
  video_generation: '视频',
};

const CAPABILITY_ORDER: Array<keyof ModelCapabilities> = [
  'text',
  'vision',
  'tool_calling',
  'json_mode',
  'reasoning',
  'streaming',
  'image_generation',
  'audio_generation',
  'video_generation',
];

function CapabilityBadges({ caps }: { caps: ModelCapabilities }) {
  const enabled = CAPABILITY_ORDER.filter((key) => Boolean(caps[key]));
  if (enabled.length === 0) {
    return <span className="text-xs text-slate-400">—</span>;
  }
  return (
    <div className="flex flex-wrap gap-1">
      {enabled.map((key) => (
        <span
          key={key}
          className="rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-medium text-blue-700"
        >
          {CAPABILITY_LABELS[key]}
        </span>
      ))}
    </div>
  );
}

interface Props {
  providerId: string;
  models: ModelRead[];
  onChanged: () => Promise<void> | void;
}

interface ModelFormState {
  name: string;
  display_name: string;
  is_default: boolean;
  enabled: boolean;
  capabilities: ModelCapabilities;
}

const EMPTY_MODEL_FORM: ModelFormState = {
  name: '',
  display_name: '',
  is_default: false,
  enabled: true,
  capabilities: {
    text: true,
    streaming: true,
    vision: false,
    tool_calling: false,
    json_mode: false,
    reasoning: false,
    image_generation: false,
    audio_generation: false,
    video_generation: false,
  },
};

function modelToForm(m: ModelRead): ModelFormState {
  return {
    name: m.name,
    display_name: m.display_name,
    is_default: m.is_default,
    enabled: m.enabled,
    capabilities: { ...EMPTY_MODEL_FORM.capabilities, ...m.capabilities },
  };
}

export default function ProviderModelsPanel({
  providerId,
  models,
  onChanged,
}: Props) {
  const [open, setOpen] = useState<'create' | string | null>(null);
  const [form, setForm] = useState<ModelFormState>(EMPTY_MODEL_FORM);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [fetching, setFetching] = useState(false);
  const [fetchMessage, setFetchMessage] = useState<{
    ok: boolean;
    text: string;
  } | null>(null);

  const startCreate = () => {
    setOpen('create');
    setForm(EMPTY_MODEL_FORM);
    setError(null);
  };

  const startEdit = (m: ModelRead) => {
    setOpen(m.id);
    setForm(modelToForm(m));
    setError(null);
  };

  const cancel = () => {
    if (submitting) return;
    setOpen(null);
    setError(null);
  };

  const submit = async () => {
    if (!form.name.trim()) {
      setError('请填写模型 name');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      if (open === 'create') {
        await createModel({
          provider_id: providerId,
          name: form.name.trim(),
          display_name: form.display_name.trim() || form.name.trim(),
          is_default: form.is_default,
          enabled: form.enabled,
          capabilities: form.capabilities,
        });
      } else if (open) {
        await updateModel(open, {
          name: form.name.trim(),
          display_name: form.display_name.trim() || form.name.trim(),
          is_default: form.is_default,
          enabled: form.enabled,
          capabilities: form.capabilities,
        });
      }
      setOpen(null);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : '保存失败');
    } finally {
      setSubmitting(false);
    }
  };

  const remove = async (m: ModelRead) => {
    if (!window.confirm(`确定删除模型 "${m.display_name || m.name}"?`)) return;
    try {
      await deleteModel(m.id);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : '删除失败');
    }
  };

  const autoFetch = async () => {
    setFetching(true);
    setFetchMessage(null);
    try {
      const result = await fetchProviderModels(providerId);
      setFetchMessage({ ok: result.ok, text: result.detail });
      if (result.ok) {
        await onChanged();
      }
    } catch (err) {
      setFetchMessage({
        ok: false,
        text: err instanceof Error ? err.message : '自动获取失败',
      });
    } finally {
      setFetching(false);
    }
  };

  const editing =
    open && open !== 'create'
      ? models.find((m) => m.id === open) ?? null
      : null;

  return (
    <div className="space-y-3 rounded-md border bg-slate-50 p-3">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm font-medium text-slate-700">
            模型列表（{models.length}）
          </div>
          {fetchMessage && (
            <div
              className={`mt-1 text-xs ${
                fetchMessage.ok ? 'text-emerald-600' : 'text-red-600'
              }`}
            >
              {fetchMessage.text}
            </div>
          )}
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={autoFetch}
            disabled={fetching}
            className="rounded border bg-white px-2 py-1 text-xs text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            {fetching ? '获取中…' : '自动获取'}
          </button>
          <button
            type="button"
            onClick={startCreate}
            className="rounded bg-brand px-2 py-1 text-xs text-white hover:bg-brand-dark"
          >
            新增模型
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded border border-red-200 bg-red-50 px-2 py-1 text-xs text-red-700">
          {error}
        </div>
      )}

      {models.length === 0 ? (
        <div className="rounded border border-dashed bg-white px-3 py-4 text-center text-xs text-slate-400">
          暂无模型。点击「自动获取」或「新增模型」开始。
        </div>
      ) : (
        <table className="min-w-full divide-y divide-slate-200 bg-white text-xs">
          <thead className="bg-slate-100 text-left text-[10px] uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-2 py-1.5">名称</th>
              <th className="px-2 py-1.5">能力</th>
              <th className="px-2 py-1.5">默认</th>
              <th className="px-2 py-1.5">启用</th>
              <th className="px-2 py-1.5"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {models.map((m) => (
              <tr key={m.id}>
                <td className="px-2 py-1.5">
                  <div className="font-medium text-slate-700">
                    {m.display_name || m.name}
                  </div>
                  <code className="text-[10px] text-slate-400">{m.name}</code>
                </td>
                <td className="px-2 py-1.5">
                  <CapabilityBadges caps={m.capabilities} />
                </td>
                <td className="px-2 py-1.5">
                  {m.is_default ? (
                    <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-700">
                      默认
                    </span>
                  ) : (
                    <span className="text-slate-300">—</span>
                  )}
                </td>
                <td className="px-2 py-1.5">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] ${
                      m.enabled
                        ? 'bg-emerald-50 text-emerald-700'
                        : 'bg-slate-100 text-slate-500'
                    }`}
                  >
                    {m.enabled ? '是' : '否'}
                  </span>
                </td>
                <td className="space-x-1 whitespace-nowrap px-2 py-1.5 text-right">
                  <button
                    type="button"
                    onClick={() => startEdit(m)}
                    className="rounded border px-1.5 py-0.5 text-[10px] text-slate-600 hover:bg-slate-100"
                  >
                    编辑
                  </button>
                  <button
                    type="button"
                    onClick={() => remove(m)}
                    className="rounded border border-red-200 px-1.5 py-0.5 text-[10px] text-red-600 hover:bg-red-50"
                  >
                    删除
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {open && (
        <div className="rounded border bg-white p-3">
          <div className="text-xs font-medium text-slate-700">
            {open === 'create'
              ? '新增模型'
              : `编辑模型 · ${editing?.display_name || editing?.name || ''}`}
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs">
            <label className="block">
              <span className="mb-1 block text-slate-500">name *</span>
              <input
                className="w-full rounded border px-2 py-1"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="例如 gpt-4o-mini"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-slate-500">display_name</span>
              <input
                className="w-full rounded border px-2 py-1"
                value={form.display_name}
                onChange={(e) =>
                  setForm({ ...form, display_name: e.target.value })
                }
                placeholder="留空则使用 name"
              />
            </label>
            <div className="col-span-2">
              <div className="mb-1 text-slate-500">能力标签</div>
              <div className="flex flex-wrap gap-2">
                {CAPABILITY_ORDER.map((key) => (
                  <label
                    key={key}
                    className="flex items-center gap-1 rounded border bg-slate-50 px-2 py-1"
                  >
                    <input
                      type="checkbox"
                      checked={Boolean(form.capabilities[key])}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          capabilities: {
                            ...form.capabilities,
                            [key]: e.target.checked,
                          },
                        })
                      }
                    />
                    <span>{CAPABILITY_LABELS[key]}</span>
                  </label>
                ))}
              </div>
            </div>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.is_default}
                onChange={(e) =>
                  setForm({ ...form, is_default: e.target.checked })
                }
              />
              <span>设为该 Provider 的默认模型</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.enabled}
                onChange={(e) =>
                  setForm({ ...form, enabled: e.target.checked })
                }
              />
              <span>启用此模型</span>
            </label>
          </div>
          <div className="mt-3 flex justify-end gap-2">
            <button
              type="button"
              onClick={cancel}
              className="rounded border px-3 py-1 text-xs text-slate-600 hover:bg-slate-50 disabled:opacity-50"
              disabled={submitting}
            >
              取消
            </button>
            <button
              type="button"
              onClick={submit}
              className="rounded bg-brand px-3 py-1 text-xs text-white hover:bg-brand-dark disabled:opacity-50"
              disabled={submitting}
            >
              {submitting ? '保存中…' : '保存'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
