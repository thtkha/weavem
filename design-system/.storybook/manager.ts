import { addons } from 'storybook/manager-api';
import { create } from 'storybook/theming';
import '../src/tokens.css';

const styles = getComputedStyle(document.documentElement);
const token = (name: string) => styles.getPropertyValue(name).trim();

// Storybook parses theme colors for contrast and needs resolved values.
const palette = token('--color-canvas') ? {
  colorPrimary: token('--color-accent'),
  colorSecondary: token('--color-accent'),
  appBg: token('--color-canvas'),
  appContentBg: token('--color-canvas'),
  appPreviewBg: token('--color-canvas'),
  appBorderColor: token('--color-border'),
  textColor: token('--color-text'),
  textMutedColor: token('--color-muted'),
  barBg: token('--color-canvas'),
  barTextColor: token('--color-muted'),
  barSelectedColor: token('--color-accent'),
  fontBase: token('--font-ui'),
  fontCode: token('--font-mono'),
} : {};

addons.setConfig({
  theme: create({
    base: 'dark',
    brandTitle: 'Weavem · Component reference',
    brandUrl: './?path=/story/reference-foundations--sheet',
    ...palette,
  }),
  initialActive: 'sidebar',
  showPanel: false,
});
