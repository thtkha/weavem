import { getViewportForBounds } from '@xyflow/react';
import type { Viewport } from './types';

type Bounds = { x: number; y: number; width: number; height: number };
type Pane = { width: number; height: number };

export const CANVAS_MIN_ZOOM = 0.25;
const padding = { top: 20, right: 20, bottom: 24, left: 52 };

function fits(bounds: Bounds, pane: Pane, view: Viewport): boolean {
  const left = view.x + bounds.x * view.zoom;
  const top = view.y + bounds.y * view.zoom;
  return left >= padding.left && left + bounds.width * view.zoom <= pane.width - padding.right
    && top >= padding.top && top + bounds.height * view.zoom <= pane.height - padding.bottom;
}

/** Reclaim the saved camera when it fits. Otherwise leave a usable current camera alone. */
export function viewportForCanvas(bounds: Bounds, pane: Pane, preferred: Viewport, current: Viewport): Viewport {
  if (fits(bounds, pane, preferred)) return preferred;
  if (fits(bounds, pane, current)) return current;
  const maxZoom = Math.max(CANVAS_MIN_ZOOM, Math.min(1, preferred.zoom));
  return getViewportForBounds(bounds, pane.width, pane.height, CANVAS_MIN_ZOOM, maxZoom, {
    top: '20px', right: '20px', bottom: '24px', left: '52px',
  });
}
