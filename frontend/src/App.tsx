import { Routes, Route, NavLink } from 'react-router-dom';
import HomePage from './pages/HomePage';
import ProvidersPage from './pages/ProvidersPage';
import McpToolsPage from './pages/McpToolsPage';
import SkillsPage from './pages/SkillsPage';
import RunsPage from './pages/RunsPage';
import RunDetailPage from './pages/RunDetailPage';
import WorkflowEditorPage from './pages/WorkflowEditorPage';
import SettingsPage from './pages/SettingsPage';
import HealthBadge from './components/HealthBadge';
import { useBackendHealth } from './hooks/useBackendHealth';

const navItem =
  'px-3 py-2 rounded-md text-sm font-medium transition-colors hover:bg-slate-100';
const navItemActive = 'bg-brand text-white hover:bg-brand-dark';

export default function App() {
  useBackendHealth();
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b bg-white px-6 py-3">
        <div className="flex items-center gap-3">
          <span className="text-lg font-bold text-brand">Lexy</span>
          <span className="text-slate-500">本地 AI 工作流编排平台</span>
        </div>
        <nav className="flex items-center gap-1">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              `${navItem} ${isActive ? navItemActive : 'text-slate-700'}`
            }
          >
            首页
          </NavLink>
          <NavLink
            to="/providers"
            className={({ isActive }) =>
              `${navItem} ${isActive ? navItemActive : 'text-slate-700'}`
            }
          >
            Providers
          </NavLink>
          <NavLink
            to="/mcp-tools"
            className={({ isActive }) =>
              `${navItem} ${isActive ? navItemActive : 'text-slate-700'}`
            }
          >
            MCP 工具
          </NavLink>
          <NavLink
            to="/skills"
            className={({ isActive }) =>
              `${navItem} ${isActive ? navItemActive : 'text-slate-700'}`
            }
          >
            Skills
          </NavLink>
          <NavLink
            to="/runs"
            className={({ isActive }) =>
              `${navItem} ${isActive ? navItemActive : 'text-slate-700'}`
            }
          >
            运行记录
          </NavLink>
          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `${navItem} ${isActive ? navItemActive : 'text-slate-700'}`
            }
          >
            设置
          </NavLink>
          <span className="ml-2">
            <HealthBadge />
          </span>
        </nav>
      </header>
      <main className="flex-1 overflow-hidden">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/providers" element={<ProvidersPage />} />
          <Route path="/mcp-tools" element={<McpToolsPage />} />
          <Route path="/skills" element={<SkillsPage />} />
          <Route path="/runs" element={<RunsPage />} />
          <Route path="/runs/:runId" element={<RunDetailPage />} />
          <Route
            path="/workflows/:workflowId"
            element={<WorkflowEditorPage />}
          />
          <Route path="/settings" element={<SettingsPage />} />
        </Routes>
      </main>
    </div>
  );
}
