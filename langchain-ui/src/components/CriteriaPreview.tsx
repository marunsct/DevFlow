import React, { useEffect, useState } from 'react';
import { ListChecks } from 'lucide-react';
import { previewBrief } from '../api';
import type { BriefPreview, RunFit } from '../types';

/** How long typing must pause before the brief is read again. */
const PAUSE_MS = 600;

/**
 * What the run will be held to, while the brief is being written (plan BG.10):
 * the acceptance criteria the run numbers from it, each "not yet" until the run
 * proves it - read with the run's own numbering and no model call.
 */
export const CriteriaPreview: React.FC<{
  brief: string;
  /** How many criteria the brief gives the run, or null when it lists too few: the start form's estimate scales with it. */
  onCount?: (count: number | null) => void;
  /** The brief's size against the measured envelope, or null before it is read: a red one asks for confirmation. */
  onFit?: (fit: RunFit | null) => void;
}> = ({ brief, onCount, onFit }) => {
  const [preview, setPreview] = useState<BriefPreview | null>(null);

  useEffect(() => {
    if (!brief.trim()) {
      onFit?.(null);
      return;
    }
    let live = true;
    const timer = setTimeout(() => {
      previewBrief(brief)
        .then((found) => {
          if (!live) return;
          setPreview(found);
          onCount?.(found.from_brief ? found.criteria.length : null);
          onFit?.(found.fit ?? null);
        })
        .catch(() => undefined);
    }, PAUSE_MS);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [brief, onCount, onFit]);

  if (!brief.trim() || !preview) return null;
  return (
    <section aria-labelledby="criteria-preview" className="rounded-xl border border-border bg-surface p-4">
      <h2 id="criteria-preview" className="flex items-center gap-2 text-sm font-semibold text-text-primary">
        <ListChecks className="h-4 w-4 text-primary" aria-hidden="true" />
        What the run will be held to
      </h2>
      {preview.from_brief ? (
        <ul className="mt-2 space-y-1">
          {preview.criteria.map((criterion) => (
            <li key={criterion.id} className="flex items-start gap-2 text-sm">
              <span className="mt-0.5 shrink-0 rounded border border-border bg-overlay px-1.5 py-0.5 text-xs font-semibold text-text-muted">not yet</span>
              <span className="text-text-secondary">
                <span className="mr-1.5 font-mono text-xs text-text-muted">{criterion.id}</span>
                {criterion.text}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-text-secondary">
          The brief lists fewer than two behaviours under a heading such as Features or Requirements, so the run will
          draw its criteria from what it understands of the product. List them, one per line, to choose them yourself.
        </p>
      )}
      {/* What the run would have to guess (plan IN.2): seen now, not at sprint 3. */}
      {preview.from_brief && (preview.without_an_interface_line?.length ?? 0) > 0 && (
        <p className="mt-3 text-sm text-text-secondary" data-testid="no-interface-line">
          {preview.without_an_interface_line.length} of {preview.criteria.length} criteria have no line in an
          Interface section saying what a person sees, sends or gets back ({preview.without_an_interface_line.join(', ')}).
          The run will guess those: name the routes, controls or commands to decide them yourself.
        </p>
      )}
      {/* F1: a stack or a model the scored runs do not support is said before the run starts. */}
      {preview.stack_support && (
        <p role="note" className="mt-3 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm text-warning" data-testid="stack-experimental">
          {preview.stack_support.said}
        </p>
      )}
      {/* What the brief's size was measured by: its criteria, its sentences when it is prose, or that it was not. */}
      {preview.fit?.size && (
        <p className="mt-3 text-sm text-text-secondary" data-testid="brief-size">
          {preview.fit.size.startsWith('size not measured')
            ? `Size not measured: ${preview.fit.size.replace(/^size not measured:\s*/, '')}.`
            : `Size: ${preview.fit.size}.`}
        </p>
      )}
      {/* Launch plan L3: a brief past the measured envelope is told so before the run starts, with its budget. */}
      {preview.fit && preview.fit.verdict !== 'green' && (
        <p role="note" className="mt-3 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm text-warning" data-testid="brief-fit">
          {preview.fit.notice || `Past the measured envelope in one way: ${preview.fit.reasons.join('; ')}.`} The run
          is tried for at most {preview.fit.budget_minutes} active minutes.
        </p>
      )}
      {(preview.vague_phrases?.length ?? 0) > 0 && (
        <p className="mt-2 text-sm text-text-secondary" data-testid="vague-phrases">
          Phrases that ask for a quality without saying what it is: {preview.vague_phrases.join(', ')}.
        </p>
      )}
    </section>
  );
};
