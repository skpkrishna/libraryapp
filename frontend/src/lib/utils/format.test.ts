import { describe, it, expect, vi, afterEach } from 'vitest';
import { formatDate, formatCurrency, formatDueDate } from './format';

describe('formatDate', () => {
  it('formats an ISO date string to readable format', () => {
    const result = formatDate('2024-03-15T10:30:00Z');
    expect(result).toBe('Mar 15, 2024');
  });

  it('formats a date without time component', () => {
    const result = formatDate('2023-12-01');
    expect(result).toContain('Dec');
    expect(result).toContain('2023');
  });

  it('handles start of year', () => {
    const result = formatDate('2024-01-01T00:00:00Z');
    expect(result).toBe('Jan 1, 2024');
  });

  it('handles end of year', () => {
    const result = formatDate('2024-12-31T12:00:00Z');
    expect(result).toBe('Dec 31, 2024');
  });
});

describe('formatCurrency', () => {
  it('formats a decimal amount to USD', () => {
    expect(formatCurrency(1.5)).toBe('$1.50');
  });

  it('formats zero', () => {
    expect(formatCurrency(0)).toBe('$0.00');
  });

  it('formats whole numbers with two decimal places', () => {
    expect(formatCurrency(10)).toBe('$10.00');
  });

  it('formats small amounts', () => {
    expect(formatCurrency(0.25)).toBe('$0.25');
  });

  it('formats large amounts with comma separators', () => {
    expect(formatCurrency(1234.56)).toBe('$1,234.56');
  });
});

describe('formatDueDate', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('returns "Due today" when due date is today', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2024-03-15T12:00:00Z'));

    const result = formatDueDate('2024-03-15T12:00:00Z');
    expect(result).toBe('Due today');
  });

  it('returns "Due tomorrow" when due date is tomorrow', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2024-03-15T10:00:00Z'));

    const result = formatDueDate('2024-03-16T10:00:00Z');
    expect(result).toBe('Due tomorrow');
  });

  it('returns "Due in X days" when due within 7 days', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2024-03-15T10:00:00Z'));

    const result = formatDueDate('2024-03-18T10:00:00Z');
    expect(result).toBe('Due in 3 days');
  });

  it('returns "Overdue (date)" when due date is past', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2024-03-15T10:00:00Z'));

    const result = formatDueDate('2024-03-10T10:00:00Z');
    expect(result).toBe('Overdue (Mar 10, 2024)');
  });

  it('returns formatted date when due date is more than 7 days away', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2024-03-15T10:00:00Z'));

    const result = formatDueDate('2024-04-01T10:00:00Z');
    expect(result).toBe('Apr 1, 2024');
  });
});
