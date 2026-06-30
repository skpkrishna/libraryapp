import { describe, it, expect } from 'vitest';

describe('Test setup', () => {
  it('vitest is configured correctly with jsdom', () => {
    expect(typeof document).toBe('object');
    expect(typeof window).toBe('object');
  });

  it('path alias @/ resolves correctly', async () => {
    // This confirms the path alias resolution works
    const setup = await import('@/test/setup');
    expect(setup).toBeDefined();
  });
});
