import {
  Activity, Box, Cable, Check, CircleAlert, CircleHelp, Info, Layers3, LoaderCircle, Lock, SlidersHorizontal,
} from 'lucide-react';
import { useId, useRef } from 'react';
import type { ButtonHTMLAttributes, ReactNode, Ref } from 'react';

const sheets = ['Foundations', 'Controls', 'Workflow', 'Density', 'Feedback'] as const;
type SheetName = typeof sheets[number];

export function ReferenceSheet({ name, title, description, children }: {
  name: SheetName;
  title: string;
  description: string;
  children: ReactNode;
}) {
  const inManager = window.parent !== window;
  function sheetHref(sheet: SheetName) {
    const id = 'reference-' + sheet.toLowerCase() + '--sheet';
    const standalone = !inManager && window.location.pathname.endsWith('/iframe.html');
    return standalone ? './iframe.html?id=' + id + '&viewMode=story' : './?path=/story/' + id;
  }
  return (
    <div data-weavem-sheet={name.toLowerCase()} className="reference-sheet">
      <header className="reference-header">
        <a className="brand" href={sheetHref('Foundations')} target={inManager ? '_parent' : undefined}>
          <span className="brand-mark"><Layers3 size={19} aria-hidden="true" /></span>
          <strong>Weavem</strong><span className="brand-divider"/><span>Component reference</span>
        </a>
        <nav aria-label="Reference sheets">
          {sheets.map((sheet) => <a key={sheet} href={sheetHref(sheet)}
            target={inManager ? '_parent' : undefined} aria-current={sheet === name ? 'page' : undefined}>{sheet}</a>)}
        </nav>
      </header>
      <main className="sheet-content">
        <div className="sheet-intro">
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
        {children}
      </main>
    </div>
  );
}

export function Panel({ title, icon, aside, children, headingRef, className = '' }: {
  title: string;
  icon?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
  headingRef?: Ref<HTMLHeadingElement>;
}) {
  const id = useId();
  return <section className={'panel ' + className} aria-labelledby={id}>
    <header className="panel-heading"><h2 id={id} ref={headingRef} tabIndex={headingRef ? -1 : undefined}>{icon && <span className="panel-heading-icon" aria-hidden="true">{icon}</span>}{title}</h2>{aside}</header>
    <div className="panel-body">{children}</div>
  </section>;
}

type Variant = 'primary' | 'secondary' | 'quiet' | 'danger';

export function Button({ variant = 'secondary', className = '', ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return <button type="button" className={'button button--' + variant + ' ' + className} {...props} />;
}

export type Tone = 'success' | 'info' | 'warning' | 'danger' | 'neutral';

const toneIcons = { success: Check, info: Info, warning: CircleAlert, danger: CircleAlert, neutral: Lock };

export function Status({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) {
  const Icon = toneIcons[tone];
  return <span className={'status tone-' + tone}><Icon size={13} aria-hidden="true" />{children}</span>;
}

export function Notice({ tone, title, children, alert = false }: {
  tone: Tone; title: string; children: ReactNode; alert?: boolean;
}) {
  const Icon = toneIcons[tone];
  return <div className={'notice tone-' + tone} role={alert ? 'alert' : undefined}>
    <Icon size={17} aria-hidden="true" /><div><strong>{title}</strong><div>{children}</div></div>
  </div>;
}

export function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return <div className="empty-state"><Box size={20} aria-hidden="true" /><strong>{title}</strong><p>{children}</p></div>;
}

export function RunProgress({ value }: { value: number }) {
  return <div className="run-progress" role="status">
    <span><LoaderCircle className="spinner" size={15} aria-hidden="true" />Simulated run in progress</span>
    <progress aria-label="Simulated run progress" value={value} max={100} /><span className="mono">{value}%</span>
  </div>;
}

export function ConfirmDialog({ title, children, trigger, onConfirm, beforeOpen, confirmLabel, variant = 'primary', disabled }: {
  title: string;
  children: ReactNode;
  trigger: ReactNode;
  onConfirm: () => void;
  beforeOpen?: () => boolean;
  confirmLabel: string;
  variant?: Variant;
  disabled?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  return <>
    <Button variant={variant === 'danger' ? 'secondary' : variant} disabled={disabled}
      onClick={() => { if (!beforeOpen || beforeOpen()) dialog.current?.showModal(); }}>{trigger}</Button>
    <dialog ref={dialog} aria-labelledby={titleId} aria-describedby={descriptionId}>
      <form method="dialog">
        <CircleHelp className="dialog-icon" size={23} aria-hidden="true" />
        <h2 id={titleId}>{title}</h2>
        <div id={descriptionId} className="dialog-description">{children}</div>
        <div className="dialog-actions">
          <Button type="submit" autoFocus>Cancel</Button>
          <Button variant={variant} onClick={() => {
            dialog.current?.close();
            onConfirm();
          }}>{confirmLabel}</Button>
        </div>
      </form>
    </dialog>
  </>;
}

export const referenceIcons = [
  { icon: Layers3, label: 'Library' },
  { icon: Box, label: 'Task' },
  { icon: Cable, label: 'Connection' },
  { icon: SlidersHorizontal, label: 'Inspector' },
  { icon: Activity, label: 'Execution' },
];
