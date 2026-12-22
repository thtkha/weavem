import type { Preview } from '@storybook/react-vite';
import '../src/tokens.css';
import '../src/gallery.css';

const preview: Preview = {
  parameters: {
    layout: 'fullscreen',
    options: {
      storySort: { order: ['Reference', ['Foundations', 'Controls', 'Workflow', 'Density', 'Feedback']] },
    },
  },
};

export default preview;
