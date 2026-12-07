import React, { useMemo, useState } from 'react';
import { Key, Link2, ZoomIn, ZoomOut, RotateCcw } from 'lucide-react';
import type { DatabaseSchema, TableSchema } from '../types/bridge';

interface ERDiagramProps {
  schema: DatabaseSchema;
  selectedTable: string | null;
  onSelectTable: (tableName: string) => void;
}

export const ERDiagram: React.FC<ERDiagramProps> = ({ schema, selectedTable, onSelectTable }) => {
  const [zoom, setZoom] = useState(1);

  // Compute deterministic grid positions for any number of tables
  const layout = useMemo(() => {
    const tables = schema.tables;
    const colsPerRow = Math.max(2, Math.min(3, Math.ceil(Math.sqrt(tables.length))));
    const cardW = 240;
    const gapX = 90;
    const gapY = 60;

    const positions: Record<string, { x: number; y: number; w: number; h: number; table: TableSchema }> = {};
    let maxRowH = 220;

    const rows: TableSchema[][] = [];
    for (let i = 0; i < tables.length; i += colsPerRow) {
      rows.push(tables.slice(i, i + colsPerRow));
    }

    let currY = 30;
    for (const row of rows) {
      maxRowH = 0;
      row.forEach((t, colIdx) => {
        const h = 42 + Math.min(t.columns.length, 9) * 22 + 12;
        maxRowH = Math.max(maxRowH, h);
        positions[t.name] = {
          x: 30 + colIdx * (cardW + gapX),
          y: currY,
          w: cardW,
          h,
          table: t,
        };
      });
      currY += maxRowH + gapY;
    }

    const totalW = Math.max(780, colsPerRow * (cardW + gapX) + 40);
    const totalH = Math.max(420, currY + 20);
    return { positions, totalW, totalH };
  }, [schema]);

  return (
    <div className="rounded-lg border border-[#252C39] bg-[#090B10] overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-[#252C39] bg-[#131722]">
        <div className="flex items-center gap-3 text-xs text-[#929BAB]">
          <span className="font-medium text-[#F1F3F8]">Interactive ER Diagram</span>
          <span>{schema.table_count} tables · {schema.relationships.length} foreign-key edges</span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.1).toFixed(2)))}
            className="p-1.5 rounded border border-[#252C39] text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] cursor-pointer"
            title="Zoom out"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <span className="text-xs font-mono text-[#929BAB] w-12 text-center">{Math.round(zoom * 100)}%</span>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(1.4, +(z + 0.1).toFixed(2)))}
            className="p-1.5 rounded border border-[#252C39] text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] cursor-pointer"
            title="Zoom in"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setZoom(1)}
            className="p-1.5 rounded border border-[#252C39] text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] cursor-pointer"
            title="Reset zoom"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="overflow-auto max-h-[560px] p-3">
        <div
          style={{
            width: layout.totalW * zoom,
            height: layout.totalH * zoom,
            position: 'relative',
          }}
        >
          <div
            style={{
              width: layout.totalW,
              height: layout.totalH,
              transform: `scale(${zoom})`,
              transformOrigin: 'top left',
              position: 'relative',
            }}
          >
            {/* Foreign key relationship connectors */}
            <svg
              width={layout.totalW}
              height={layout.totalH}
              className="absolute inset-0 pointer-events-none"
            >
              <defs>
                <marker
                  id="er-arrow"
                  viewBox="0 0 10 10"
                  refX="8"
                  refY="5"
                  markerWidth="6"
                  markerHeight="6"
                  orient="auto-start-reverse"
                >
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="#53D7E8" />
                </marker>
              </defs>
              {schema.relationships.map((rel, idx) => {
                const fromBox = layout.positions[rel.from_table];
                const toBox = layout.positions[rel.to_table];
                if (!fromBox || !toBox) return null;
                const x1 = fromBox.x + fromBox.w / 2;
                const y1 = fromBox.y + fromBox.h / 2;
                const x2 = toBox.x + toBox.w / 2;
                const y2 = toBox.y + toBox.h / 2;
                const midX = (x1 + x2) / 2;
                const isHighlighted =
                  selectedTable === rel.from_table || selectedTable === rel.to_table;
                return (
                  <g key={`${rel.from_table}-${rel.from_column}-${rel.to_table}-${idx}`}>
                    <path
                      d={`M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`}
                      fill="none"
                      stroke={isHighlighted ? '#53D7E8' : '#2E3748'}
                      strokeWidth={isHighlighted ? 2 : 1.3}
                      strokeDasharray={isHighlighted ? undefined : '4 3'}
                      markerEnd="url(#er-arrow)"
                    />
                  </g>
                );
              })}
            </svg>

            {/* Table cards */}
            {Object.values(layout.positions).map(({ x, y, w, h, table }) => {
              const isSelected = selectedTable === table.name;
              return (
                <div
                  key={table.name}
                  onClick={() => onSelectTable(table.name)}
                  style={{ left: x, top: y, width: w, minHeight: h }}
                  className={`absolute rounded-lg border transition-colors cursor-pointer bg-[#131722] ${
                    isSelected
                      ? 'border-[#8B7CFF] ring-1 ring-[#8B7CFF]/40'
                      : 'border-[#252C39] hover:border-[#3D475C]'
                  }`}
                >
                  <div className="flex items-center justify-between px-3 py-2 border-b border-[#252C39] bg-[#191F2B] rounded-t-lg">
                    <span className="text-xs font-semibold text-[#F1F3F8] font-mono truncate">
                      {table.name}
                    </span>
                    <span className="text-[10px] font-mono text-[#929BAB]">
                      {table.row_count} rows
                    </span>
                  </div>
                  <div className="px-2.5 py-1.5 space-y-1">
                    {table.columns.slice(0, 9).map((col) => (
                      <div
                        key={col.name}
                        className="flex items-center justify-between text-[11px] leading-tight"
                      >
                        <span className="inline-flex items-center gap-1.5 truncate text-[#F1F3F8] font-mono">
                          {col.is_primary_key ? (
                            <Key className="w-3 h-3 text-[#8B7CFF] shrink-0" />
                          ) : col.is_foreign_key ? (
                            <Link2 className="w-3 h-3 text-[#53D7E8] shrink-0" />
                          ) : (
                            <span className="w-3 inline-block shrink-0" />
                          )}
                          <span className="truncate">{col.name}</span>
                        </span>
                        <span className="text-[10px] text-[#626C7C] font-mono ml-2 shrink-0">
                          {col.data_type}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};
