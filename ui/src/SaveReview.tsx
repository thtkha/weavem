import { useEffect, useRef } from 'react';
import { Button } from './components/Button';

export type SaveReviewData = {
  allowed: boolean;
  reviewToken?: string;
  source?: string;
  changes: { path: string; diff: string }[];
  affectedFlows: string[];
  currentRevision?: string | null;
};

export class BridgeError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly currentRevision?: string,
    readonly affectedFlows: string[] = [],
  ) { super(message); }
}

export function bridgeError(status: number, payload: unknown): BridgeError {
  const body = payload && typeof payload === 'object' ? payload as Record<string, unknown> : {};
  return new BridgeError(
    typeof body.error === 'string' ? body.error : `Editor bridge request failed (${status})`,
    status,
    typeof body.code === 'string' ? body.code : undefined,
    typeof body.currentRevision === 'string' ? body.currentRevision : undefined,
    Array.isArray(body.affectedFlows) ? body.affectedFlows.filter((name) => typeof name === 'string') : [],
  );
}

export function SaveReview({ name, review, onDecision }: { name: string; review: SaveReviewData; onDecision: (accepted: boolean) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const keepEditing = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    keepEditing.current?.focus();
    return () => element?.close();
  }, []);

  return <dialog ref={dialog} className="confirm-dialog save-review" aria-labelledby="save-review-title"
    onCancel={(event) => { event.preventDefault(); onDecision(false); }}>
    <h2 id="save-review-title">Review project changes</h2>
    <p>Save <code>{name}</code> to the project. Your browser draft stays available if you cancel.</p>
    {review.currentRevision && <details><summary>Project revision</summary><code>{review.currentRevision}</code></details>}
    {review.affectedFlows.length > 0 && <p>Affected flows <strong>{review.affectedFlows.join(', ')}</strong></p>}
    <div className="save-review-files">
      {review.changes.map(({ path, diff }, index) => <details key={path} open={index === 0}>
        <summary><code>{path}</code></summary>
        <pre tabIndex={0}>{diff}</pre>
      </details>)}
    </div>
    <div className="dialog-actions">
      <Button ref={keepEditing} onClick={() => onDecision(false)}>Keep editing</Button>
      <Button variant="primary" onClick={() => onDecision(true)}>Confirm save</Button>
    </div>
  </dialog>;
}
