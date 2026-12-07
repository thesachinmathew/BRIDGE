import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Pencil, Play, Plus, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import type { SavedQueryItem } from '../types/bridge';

export const SavedQueriesPage: React.FC = () => {
  const navigate = useNavigate();
  const [items, setItems] = useState<SavedQueryItem[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('General');
  const [description, setDescription] = useState('');
  const [nl, setNl] = useState('');
  const [sql, setSql] = useState('');

  const load = async () => {
    const res = await api.listSavedQueries();
    setItems(res.saved_queries);
  };

  useEffect(() => {
    load();
  }, []);

  const openNew = () => {
    setEditingId(null);
    setTitle('');
    setCategory('General');
    setDescription('');
    setNl('');
    setSql('');
    setModalOpen(true);
  };

  const openEdit = (item: SavedQueryItem) => {
    setEditingId(item.id);
    setTitle(item.title);
    setCategory(item.category);
    setDescription(item.description);
    setNl(item.natural_language);
    setSql(item.sql_query);
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editingId !== null) {
      await api.updateSavedQuery(editingId, {
        title,
        category,
        description,
        natural_language: nl,
        sql_query: sql,
      });
    } else {
      await api.createSavedQuery({
        title,
        category,
        description,
        natural_language: nl,
        sql_query: sql,
      });
    }
    setModalOpen(false);
    load();
  };

  const handleDelete = async (id: number) => {
    await api.deleteSavedQuery(id);
    load();
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-4"
    >
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-[#F1F3F8]">Saved Queries</h2>
          <p className="text-xs text-[#929BAB]">
            Reusable natural-language queries and SQL templates stored locally.
          </p>
        </div>
        <button
          type="button"
          onClick={openNew}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#8B7CFF] text-[#090B10] text-xs font-semibold cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" />
          New Saved Query
        </button>
      </div>

      {items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-[#252C39] bg-[#131722] p-10 text-center text-xs text-[#929BAB]">
          No saved queries yet. Save any query from Query Studio or create one here.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {items.map((item) => (
            <div
              key={item.id}
              className="rounded-xl border border-[#252C39] bg-[#131722] p-4 space-y-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-[#F1F3F8]">{item.title}</div>
                  <div className="text-[11px] text-[#8B7CFF]">{item.category}</div>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => navigate('/studio', { state: { initialQuery: item.natural_language } })}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#8B7CFF]/15 text-[#8B7CFF] text-xs cursor-pointer"
                  >
                    <Play className="w-3 h-3" />
                    Run
                  </button>
                  <button
                    type="button"
                    onClick={() => openEdit(item)}
                    className="p-1.5 rounded text-[#929BAB] hover:text-[#F1F3F8] cursor-pointer"
                  >
                    <Pencil className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    className="p-1.5 rounded text-[#929BAB] hover:text-red-400 cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              {item.description && <p className="text-xs text-[#929BAB]">{item.description}</p>}
              <div className="text-xs text-[#F1F3F8] bg-[#0E1118] px-3 py-1.5 rounded border border-[#252C39]">
                “{item.natural_language}”
              </div>
              <pre className="text-[11px] font-mono text-[#53D7E8] bg-[#090B10] px-3 py-2 rounded border border-[#252C39] overflow-x-auto">
                {item.sql_query}
              </pre>
            </div>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleSave}
            className="w-full max-w-lg rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3 text-xs"
          >
            <h3 className="text-sm font-semibold text-[#F1F3F8]">
              {editingId !== null ? 'Edit Saved Query' : 'Create Saved Query'}
            </h3>
            <input
              type="text"
              required
              placeholder="Title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
            />
            <input
              type="text"
              placeholder="Category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
            />
            <input
              type="text"
              placeholder="Description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
            />
            <textarea
              rows={2}
              required
              placeholder="Natural language sentence"
              value={nl}
              onChange={(e) => setNl(e.target.value)}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
            />
            <textarea
              rows={3}
              required
              placeholder="SQL query"
              value={sql}
              onChange={(e) => setSql(e.target.value)}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="px-3 py-1.5 rounded border border-[#252C39] text-[#929BAB] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-1.5 rounded bg-[#8B7CFF] text-[#090B10] font-semibold cursor-pointer"
              >
                Save
              </button>
            </div>
          </form>
        </div>
      )}
    </motion.div>
  );
};
