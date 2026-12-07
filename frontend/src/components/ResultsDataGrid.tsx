import React, { useMemo, useState } from 'react';
import {
  ColumnDef,
  SortingState,
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table';
import { ArrowUpDown, BarChart3, Check, Copy, Download, Search, Table2 } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { exportRowsToCSV } from '../utils/export';

interface ResultsDataGridProps {
  columns: string[];
  rows: Array<Record<string, unknown>>;
  executionTimeMs?: number;
  emptyMessage?: string;
}

export const ResultsDataGrid: React.FC<ResultsDataGridProps> = ({
  columns,
  rows,
  executionTimeMs,
  emptyMessage = 'Query executed successfully and returned 0 matching records.',
}) => {
  const [sorting, setSorting] = useState<SortingState>([]);
  const [globalFilter, setGlobalFilter] = useState('');
  const [copied, setCopied] = useState(false);
  const [viewMode, setViewMode] = useState<'table' | 'chart'>('table');

  const tableColumns = useMemo<ColumnDef<Record<string, unknown>>[]>(
    () =>
      columns.map((col) => ({
        accessorKey: col,
        header: col,
        cell: (info) => {
          const v = info.getValue();
          if (v === null || v === undefined) {
            return <span className="text-[#626C7C] italic font-mono text-xs">NULL</span>;
          }
          return <span className="font-mono text-xs text-[#F1F3F8]">{String(v)}</span>;
        },
      })),
    [columns]
  );

  const table = useReactTable({
    data: rows,
    columns: tableColumns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize: 15 } },
  });

  // Detect whether results can be meaningfully charted (1 label column + 1 numeric column, <= 40 rows)
  const chartSpec = useMemo(() => {
    if (rows.length === 0 || columns.length < 2 || rows.length > 50) return null;
    let labelCol: string | null = null;
    let numCol: string | null = null;
    for (const col of columns) {
      const sample = rows.find((r) => r[col] !== null && r[col] !== undefined)?.[col];
      if (typeof sample === 'number' && !col.endsWith('_id')) {
        if (!numCol) numCol = col;
      } else if (typeof sample === 'string' && !labelCol) {
        labelCol = col;
      }
    }
    if (!labelCol || !numCol) return null;
    return {
      labelCol,
      numCol,
      data: rows.slice(0, 20).map((r) => ({
        label: String(r[labelCol!] ?? ''),
        value: Number(r[numCol!] ?? 0),
      })),
    };
  }, [columns, rows]);

  const handleCopyJSON = async () => {
    await navigator.clipboard.writeText(JSON.stringify(rows, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  if (columns.length === 0) {
    return (
      <div className="rounded-lg border border-[#252C39] bg-[#0E1118] p-8 text-center text-sm text-[#929BAB]">
        Execute a query to inspect live database records here.
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-[#252C39] bg-[#0E1118] overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 border-b border-[#252C39] bg-[#131722]">
        <div className="flex items-center gap-3">
          <span className="text-xs font-medium text-[#F1F3F8]">
            {rows.length} {rows.length === 1 ? 'row' : 'rows'} · {columns.length} columns
          </span>
          {typeof executionTimeMs === 'number' && (
            <span className="text-[11px] font-mono text-[#53D7E8] bg-[#53D7E8]/10 border border-[#53D7E8]/20 px-2 py-0.5 rounded">
              {executionTimeMs.toFixed(2)} ms
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#626C7C] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={globalFilter}
              onChange={(e) => setGlobalFilter(e.target.value)}
              placeholder="Filter rows..."
              className="pl-8 pr-2.5 py-1 text-xs rounded border border-[#252C39] bg-[#090B10] text-[#F1F3F8] placeholder:text-[#626C7C] focus:outline-none focus:border-[#8B7CFF]"
            />
          </div>

          {chartSpec && (
            <div className="inline-flex rounded border border-[#252C39] bg-[#090B10] p-0.5">
              <button
                type="button"
                onClick={() => setViewMode('table')}
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs cursor-pointer ${
                  viewMode === 'table' ? 'bg-[#191F2B] text-[#F1F3F8]' : 'text-[#929BAB]'
                }`}
              >
                <Table2 className="w-3.5 h-3.5" />
                Grid
              </button>
              <button
                type="button"
                onClick={() => setViewMode('chart')}
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs cursor-pointer ${
                  viewMode === 'chart' ? 'bg-[#191F2B] text-[#F1F3F8]' : 'text-[#929BAB]'
                }`}
              >
                <BarChart3 className="w-3.5 h-3.5" />
                Chart
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={handleCopyJSON}
            disabled={rows.length === 0}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-xs text-[#929BAB] hover:text-[#F1F3F8] border border-[#252C39] hover:bg-[#191F2B] disabled:opacity-40 cursor-pointer"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>

          <button
            type="button"
            onClick={() => exportRowsToCSV(columns, rows, 'bridge-query-results.csv')}
            disabled={rows.length === 0}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-xs text-[#929BAB] hover:text-[#F1F3F8] border border-[#252C39] hover:bg-[#191F2B] disabled:opacity-40 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            CSV
          </button>
        </div>
      </div>

      {rows.length === 0 ? (
        <div className="p-8 text-center text-xs text-[#929BAB]">{emptyMessage}</div>
      ) : viewMode === 'chart' && chartSpec ? (
        <div className="p-4 h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartSpec.data} margin={{ top: 10, right: 16, left: 0, bottom: 24 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#252C39" />
              <XAxis
                dataKey="label"
                tick={{ fill: '#929BAB', fontSize: 11 }}
                axisLine={{ stroke: '#252C39' }}
                angle={-18}
                textAnchor="end"
                height={52}
              />
              <YAxis tick={{ fill: '#929BAB', fontSize: 11 }} axisLine={{ stroke: '#252C39' }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#131722',
                  borderColor: '#252C39',
                  color: '#F1F3F8',
                  fontSize: '12px',
                }}
              />
              <Bar dataKey="value" name={chartSpec.numCol} fill="#8B7CFF" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                {table.getHeaderGroups().map((hg) => (
                  <tr key={hg.id} className="border-b border-[#252C39] bg-[#131722]/70">
                    {hg.headers.map((header) => (
                      <th
                        key={header.id}
                        onClick={header.column.getToggleSortingHandler()}
                        className="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-[#929BAB] cursor-pointer select-none hover:text-[#F1F3F8] whitespace-nowrap"
                      >
                        <span className="inline-flex items-center gap-1.5">
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          <ArrowUpDown className="w-3 h-3 text-[#626C7C]" />
                        </span>
                      </th>
                    ))}
                  </tr>
                ))}
              </thead>
              <tbody className="divide-y divide-[#252C39]/70">
                {table.getRowModel().rows.map((row) => (
                  <tr key={row.id} className="hover:bg-[#191F2B]/50 transition-colors">
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id} className="px-3.5 py-2 whitespace-nowrap">
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between px-4 py-2 border-t border-[#252C39] bg-[#131722] text-xs text-[#929BAB]">
            <span>
              Page {table.getState().pagination.pageIndex + 1} of {Math.max(1, table.getPageCount())}
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => table.previousPage()}
                disabled={!table.getCanPreviousPage()}
                className="px-2.5 py-1 rounded border border-[#252C39] hover:bg-[#191F2B] disabled:opacity-40 cursor-pointer"
              >
                Previous
              </button>
              <button
                type="button"
                onClick={() => table.nextPage()}
                disabled={!table.getCanNextPage()}
                className="px-2.5 py-1 rounded border border-[#252C39] hover:bg-[#191F2B] disabled:opacity-40 cursor-pointer"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
