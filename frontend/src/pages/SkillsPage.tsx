import { useEffect, useState } from 'react';
import { api } from '../api/client';

interface SkillSummary {
  id: string;
  name: string;
  description: string;
  recommended_model_capabilities: string[];
  recommended_mcp_tools: string[];
}

interface SkillDetail extends SkillSummary {
  default_system_prompt: string;
  default_user_prompt: string;
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  execution_notes: string;
}

interface SkillTestResult {
  skill_id: string;
  rendered_system_prompt: string;
  rendered_user_prompt: string;
  message: string;
}

function SkillCard({
  skill,
  onSelect,
}: {
  skill: SkillSummary;
  onSelect: (id: string) => void;
}) {
  return (
    <div
      className="cursor-pointer rounded border bg-white p-4 transition hover:border-brand hover:shadow-sm"
      onClick={() => onSelect(skill.id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === 'Enter' && onSelect(skill.id)}
    >
      <div className="flex items-center gap-2">
        <span className="font-medium">{skill.name}</span>
        <span className="text-xs text-slate-400 font-mono">{skill.id}</span>
      </div>
      <p className="mt-1 text-sm text-slate-500">{skill.description}</p>
      <div className="mt-2 flex flex-wrap gap-1">
        {skill.recommended_model_capabilities.map((cap) => (
          <span key={cap} className="rounded bg-blue-50 px-1.5 py-0.5 text-xs text-blue-700">
            {cap}
          </span>
        ))}
        {skill.recommended_mcp_tools.map((tool) => (
          <span key={tool} className="rounded bg-green-50 px-1.5 py-0.5 text-xs text-green-700">
            {tool}
          </span>
        ))}
      </div>
    </div>
  );
}

function SkillDetailPanel({
  skillId,
  onClose,
}: {
  skillId: string;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<SkillDetail | null>(null);
  const [testing, setTesting] = useState(false);
  const [testInput, setTestInput] = useState('{}');
  const [testResult, setTestResult] = useState<SkillTestResult | null>(null);

  useEffect(() => {
    api.get<SkillDetail>(`/skills/${skillId}`).then((r) => setDetail(r.data));
    setTestResult(null);
  }, [skillId]);

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const input_data = JSON.parse(testInput);
      const { data } = await api.post<SkillTestResult>(`/skills/${skillId}/test`, { input_data });
      setTestResult(data);
    } catch (e: unknown) {
      setTestResult({
        skill_id: skillId,
        rendered_system_prompt: '',
        rendered_user_prompt: '',
        message: e instanceof Error ? e.message : '测试失败',
      });
    } finally {
      setTesting(false);
    }
  };

  if (!detail) {
    return (
      <div className="flex h-full items-center justify-center text-slate-500">
        加载中...
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="flex items-center justify-between border-b p-4">
        <div>
          <h2 className="text-lg font-semibold">{detail.name}</h2>
          <p className="text-sm text-slate-500 font-mono">{detail.id}</p>
        </div>
        <button onClick={onClose} className="rounded px-3 py-1 text-sm hover:bg-slate-100">
          关闭
        </button>
      </div>

      <div className="p-4 space-y-4">
        <p className="text-sm text-slate-600">{detail.description}</p>

        {detail.execution_notes && (
          <div className="rounded bg-amber-50 p-2 text-xs text-amber-800">
            <span className="font-medium">执行说明：</span> {detail.execution_notes}
          </div>
        )}

        <div>
          <h3 className="text-sm font-medium text-slate-700">System Prompt</h3>
          <pre className="mt-1 max-h-32 overflow-auto rounded bg-slate-50 p-2 text-xs whitespace-pre-wrap">
            {detail.default_system_prompt}
          </pre>
        </div>

        <div>
          <h3 className="text-sm font-medium text-slate-700">User Prompt</h3>
          <pre className="mt-1 max-h-32 overflow-auto rounded bg-slate-50 p-2 text-xs whitespace-pre-wrap">
            {detail.default_user_prompt}
          </pre>
        </div>

        <div>
          <h3 className="text-sm font-medium text-slate-700">输入 Schema</h3>
          <pre className="mt-1 max-h-32 overflow-auto rounded bg-slate-50 p-2 text-xs">
            {JSON.stringify(detail.input_schema, null, 2)}
          </pre>
        </div>

        <div>
          <h3 className="text-sm font-medium text-slate-700">输出 Schema</h3>
          <pre className="mt-1 max-h-32 overflow-auto rounded bg-slate-50 p-2 text-xs">
            {JSON.stringify(detail.output_schema, null, 2)}
          </pre>
        </div>

        {/* Test */}
        <div className="rounded border p-3">
          <h3 className="text-sm font-medium text-slate-700">测试 Prompt 渲染</h3>
          <textarea
            className="mt-2 w-full rounded border p-2 text-xs font-mono"
            rows={3}
            value={testInput}
            onChange={(e) => setTestInput(e.target.value)}
            placeholder='{"input": "制作一个关于AI的视频"}'
          />
          <button
            onClick={handleTest}
            disabled={testing}
            className="mt-2 rounded bg-brand px-3 py-1 text-sm text-white hover:bg-brand-dark disabled:opacity-50"
          >
            {testing ? '渲染中...' : '测试'}
          </button>

          {testResult && (
            <div className="mt-2 space-y-2">
              <div className="rounded bg-slate-50 p-2">
                <div className="text-xs font-medium text-slate-500">渲染后 System Prompt:</div>
                <pre className="mt-1 text-xs whitespace-pre-wrap">{testResult.rendered_system_prompt}</pre>
              </div>
              <div className="rounded bg-slate-50 p-2">
                <div className="text-xs font-medium text-slate-500">渲染后 User Prompt:</div>
                <pre className="mt-1 text-xs whitespace-pre-wrap">{testResult.rendered_user_prompt}</pre>
              </div>
              <p className="text-xs text-slate-400">{testResult.message}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function SkillsPage() {
  const [skills, setSkills] = useState<SkillSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedSkillId, setSelectedSkillId] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<SkillSummary[]>('/skills')
      .then((r) => {
        setSkills(r.data);
        setError('');
      })
      .catch((e) => setError(e.message ?? '加载失败'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="flex h-full">
      <div className="flex-1 overflow-y-auto border-r p-6">
        <div className="mx-auto max-w-3xl">
          <h1 className="text-xl font-semibold">Skill 管理</h1>
          <p className="mt-1 text-sm text-slate-500">
            内置 {skills.length} 个 Skill（只读）
          </p>

          {error && (
            <div className="mt-4 rounded bg-red-50 p-3 text-sm text-red-700">{error}</div>
          )}

          {loading ? (
            <div className="mt-8 text-center text-slate-500">加载中...</div>
          ) : (
            <div className="mt-4 space-y-3">
              {skills.map((skill) => (
                <SkillCard key={skill.id} skill={skill} onSelect={setSelectedSkillId} />
              ))}
            </div>
          )}
        </div>
      </div>

      {selectedSkillId && (
        <div className="w-[450px] border-l bg-white">
          <SkillDetailPanel
            skillId={selectedSkillId}
            onClose={() => setSelectedSkillId(null)}
          />
        </div>
      )}
    </div>
  );
}
