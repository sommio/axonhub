// @vitest-environment happy-dom
// 职责: 验证自服务用量趋势图、汇总卡片和时间桶明细的精确渲染。
// 关联文件:
//   frontend/src/features/apikeys/self-usage/usage-chart.tsx
//   frontend/src/features/apikeys/self-usage/data.ts
//   frontend/src/locales/en/apikeys.json
//   frontend/src/locales/zh-CN/apikeys.json
// 遵循的 Rules:
//   .agents/rules/frontend-general.md
// 注意事项:
//   Recharts 在 effect 中上报尺寸，必须客户端挂载并固定 ResponsiveContainer 尺寸后才能断言图表内部 SVG。
import { act, cloneElement, createElement, isValidElement, type ReactElement, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { afterEach, describe, expect, it, vi } from 'vitest';
import i18n from '@/lib/i18n';
import type { APIKeyUsageResponse } from './data';
import { APIKeyUsageChart } from './usage-chart';

vi.mock('recharts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('recharts')>();
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: ReactNode }) =>
      isValidElement(children)
        ? cloneElement(children as ReactElement<{ width?: number; height?: number }>, { width: 640, height: 320 })
        : null,
  };
});

const usage: APIKeyUsageResponse = {
  request_count: 1235,
  total_tokens: 56989,
  total_cost: 1.25,
  start_time: '2025-03-04T00:00:00Z',
  end_time: '2025-03-06T00:00:00Z',
  bucket: 'day',
  buckets: [
    {
      start_time: '2025-03-04T00:00:00Z',
      end_time: '2025-03-05T00:00:00Z',
      request_count: 1234,
      total_tokens: 56789,
      total_cost: 0.75,
    },
    {
      start_time: '2025-03-05T00:00:00Z',
      end_time: '2025-03-06T00:00:00Z',
      request_count: 1,
      total_tokens: 200,
      total_cost: 0.5,
    },
  ],
};

let container: HTMLDivElement | null = null;

afterEach(() => {
  container?.remove();
  container = null;
});

describe('APIKeyUsageChart', () => {
  it('renders totals, the composed chart SVG, and exact bucket details', async () => {
    await i18n.changeLanguage('en');
    container = document.createElement('div');
    document.body.appendChild(container);
    const root = createRoot(container);

    await act(async () => {
      root.render(createElement(APIKeyUsageChart, { usage }));
    });

    expect(container.querySelector('[data-testid="api-key-usage-chart"] svg.recharts-surface')).not.toBeNull();
    expect(container.querySelectorAll('.recharts-bar-rectangle')).toHaveLength(2);
    expect(container.querySelectorAll('.recharts-line-curve')).toHaveLength(2);
    expect(container.textContent).toContain('Mar 4, 2025');

    const rows = container.querySelectorAll('[data-testid="api-key-usage-bucket-row"]');
    expect(rows).toHaveLength(2);
    expect(rows[0].textContent).toContain('2025');
    expect(rows[0].textContent).toContain('1,234');
    expect(rows[0].textContent).toContain('56,789');
    expect(rows[0].textContent).not.toContain('1.2K');
    expect(container.querySelector('[data-testid="api-key-usage-summary-requests"]')?.textContent).toContain('1.2K');
    expect(container.querySelector('[data-testid="api-key-usage-summary-tokens"]')?.textContent).toContain('57K');
    expect(container.querySelector('[data-testid="api-key-usage-summary-cost"]')?.textContent).toContain('1.25');

    await act(async () => {
      root.unmount();
    });
  });
});
