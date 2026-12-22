import type { Meta, StoryObj } from '@storybook/react-vite';
import { Palette, Ruler, Type } from 'lucide-react';
import { Panel, ReferenceSheet, referenceIcons } from './primitives';

const palette = [
  ['Canvas', 'canvas'], ['Panel', 'panel'], ['Surface', 'surface'], ['Control', 'control'],
  ['Text', 'text'], ['Muted text', 'muted'], ['Sage accent', 'accent'], ['Selection', 'selected'], ['Focus', 'focus'],
  ['Success', 'success'], ['Information', 'info'], ['Warning', 'warning'], ['Danger', 'danger'], ['Neutral', 'neutral'],
];
const typeScale = [
  ['Title', 'title', '32 px', 'Compose a workflow'],
  ['Section', 'xl', '20 px', 'Execution details'],
  ['Component', 'lg', '16 px', 'Task inspector'],
  ['Body', 'base', '14 px', 'Configure inputs and review outputs.'],
  ['Label', 'sm', '12 px', 'Source field'],
  ['Metadata', 'xs', '11 px', 'Synthetic source · Local'],
];
const spacing = [1, 2, 3, 4, 5, 6, 8, 10, 12];

function Foundations() {
  return <ReferenceSheet name="Foundations" title="Foundations"
    description="The color, type, spacing and icon roles used throughout the Weavem workbench.">
    <Panel title="Color roles" icon={<Palette size={17} />}>
      <div className="palette">
        {palette.map(([label, token]) => <div className="swatch" key={token}>
          <div className="swatch-color" style={{ backgroundColor: 'var(--color-' + token + ')' }} />
          <div><strong>{label}</strong><code>--color-{token}</code></div>
        </div>)}
      </div>
    </Panel>
    <div className="reference-columns">
      <Panel title="Type scale" icon={<Type size={17} />}>
        <div className="type-scale">
          {typeScale.map(([label, size, px, sample]) => <div key={size}>
            <span className="small muted">{label} <code>{px}</code></span>
            <span style={{ fontSize: 'var(--text-' + size + ')' }}>{sample}</span>
          </div>)}
          <div><span className="small muted">Identifier</span><code>sales_forecast</code></div>
        </div>
      </Panel>
      <div className="stack">
        <Panel title="Spacing rhythm" icon={<Ruler size={17} />}>
          <div className="spacing-list">
            {spacing.map((step) => <div key={step}><code>{step * 4} px</code>
              <span style={{ width: 'var(--space-' + step + ')' }} /><code>--space-{step}</code>
            </div>)}
          </div>
        </Panel>
        <Panel title="Icon vocabulary">
          <div className="icon-samples">{referenceIcons.map(({ icon: Icon, label }) =>
            <div key={label}><Icon size={20} aria-hidden="true" /><span>{label}</span></div>)}</div>
        </Panel>
      </div>
    </div>
  </ReferenceSheet>;
}
const meta = { title: 'Reference/Foundations', component: Foundations } satisfies Meta<typeof Foundations>;
export default meta;
export const Sheet: StoryObj<typeof meta> = {};
