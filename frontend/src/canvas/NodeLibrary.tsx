import type { DragEvent } from 'react';
import { NODE_CATALOG, NODE_DRAG_MIME, type NodeKind } from './nodeCatalog';

interface NodeLibraryProps {
  /** Optional callback fired when the user clicks a library item. */
  onAdd?: (kind: NodeKind) => void;
}

/**
 * Left-side node library panel (req.md section 6.2.2).
 *
 * Each library item is draggable. Drop handling lives in the canvas:
 * see {@link WorkflowCanvas} for the matching `onDragOver` / `onDrop`
 * implementation. Dragging emits the node kind through a custom MIME
 * type; we also fall back to `text/plain` so browsers without the
 * custom type still work.
 */
export default function NodeLibrary({ onAdd }: NodeLibraryProps) {
  const handleDragStart = (event: DragEvent<HTMLDivElement>, kind: NodeKind) => {
    event.dataTransfer.effectAllowed = 'copy';
    event.dataTransfer.setData(NODE_DRAG_MIME, kind);
    event.dataTransfer.setData('text/plain', kind);
  };

  return (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r bg-slate-50">
      <div className="border-b bg-white px-4 py-3">
        <h2 className="text-sm font-semibold text-slate-900">节点库</h2>
        <p className="mt-0.5 text-xs text-slate-500">
          拖拽到画布 · 共 {NODE_CATALOG.length} 个节点
        </p>
      </div>
      <div className="flex-1 overflow-y-auto px-3 py-3">
        <ul className="space-y-2">
          {NODE_CATALOG.map((meta) => (
            <li key={meta.kind}>
              <div
                role="button"
                tabIndex={0}
                draggable
                onDragStart={(e) => handleDragStart(e, meta.kind)}
                onClick={() => onAdd?.(meta.kind)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onAdd?.(meta.kind);
                  }
                }}
                className="group flex cursor-grab items-start gap-3 rounded-md border bg-white p-2.5 shadow-sm transition-shadow hover:shadow-md focus:outline-none focus:ring-2 focus:ring-brand/40 active:cursor-grabbing"
              >
                <span
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded text-[11px] font-semibold ${meta.accent}`}
                >
                  {meta.icon}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium text-slate-900">
                    {meta.label}
                  </div>
                  <p
                    className="line-clamp-2 text-[11px] text-slate-500"
                    title={meta.description}
                  >
                    {meta.description}
                  </p>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </div>
      <div className="border-t bg-white px-4 py-2 text-[11px] text-slate-400">
        提示：双击库节点或拖入画布即可添加
      </div>
    </aside>
  );
}
