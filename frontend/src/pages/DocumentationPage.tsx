import React from 'react';
import { motion } from 'framer-motion';

export const DocumentationPage: React.FC = () => (
  <motion.div
    initial={{ opacity: 0, y: 6 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.18 }}
    className="max-w-4xl space-y-5 text-xs leading-relaxed text-[#929BAB]"
  >
    <section className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-2">
      <h2 className="text-base font-semibold text-[#F1F3F8]">BRIDGE Architecture &amp; Engineering Scope</h2>
      <p>
        BRIDGE is a local natural-language-to-SQL platform powered exclusively by deterministic rule-based language processing, local dictionary matching, schema-aware entity linking, and SQLGlot AST validation. No LLMs, external inference endpoints, or cloud APIs are used at any stage.
      </p>
    </section>

    <section className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3">
      <h3 className="text-sm font-semibold text-[#F1F3F8]">12-Stage Deterministic Pipeline</h3>
      <ol className="list-decimal list-inside space-y-1">
        <li>Text normalization (preserving quoted values, dates, numbers, and logical operators such as not, without, never, between).</li>
        <li>Morphological tokenization &amp; lemmatization.</li>
        <li>Priority-ordered multiword phrase recognition before single-token lookup.</li>
        <li>Vocabulary &amp; synonym matching with RapidFuzz spelling-variation tolerance.</li>
        <li>Rule-based multi-operation intent classification and unsafe-verb detection.</li>
        <li>Dynamic database inspection for tables, columns, foreign keys, and categorical literals.</li>
        <li>Shortest-path foreign-key graph traversal for INNER JOIN and LEFT JOIN resolution.</li>
        <li>Structured condition extraction (WHERE, HAVING, BETWEEN, LIKE, IS NULL, date comparisons).</li>
        <li>Transparent 6-factor confidence evaluation and ambiguity/clarification gating.</li>
        <li>Intermediate StructuredQuery representation (IR) construction.</li>
        <li>SQLGlot AST read-only validation, table/column verification, and row-limit enforcement.</li>
        <li>Read-only SQLite URI execution with timeout protection and EXPLAIN QUERY PLAN inspection.</li>
      </ol>
    </section>

    <section className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-2">
      <h3 className="text-sm font-semibold text-[#F1F3F8]">Security Boundaries &amp; Limitations</h3>
      <p>
        Only single-statement read-only SELECT queries are permitted. INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE, ATTACH, DETACH, and PRAGMA statements are rejected at both the NLP intent layer and the SQLGlot AST validator. Requests with ambiguous time frames (such as &ldquo;recent&rdquo;) or unrecognized schema entities pause for clarification rather than guessing.
      </p>
    </section>
  </motion.div>
);
