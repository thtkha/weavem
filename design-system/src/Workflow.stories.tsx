import type { Meta, StoryObj } from '@storybook/react-vite';
import { Workflow } from './Workflow';

const meta = { title: 'Reference/Workflow', component: Workflow } satisfies Meta<typeof Workflow>;
export default meta;
export const Sheet: StoryObj<typeof meta> = {};
