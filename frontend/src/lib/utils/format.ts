/**
 * Formats an ISO date string to a human-readable format.
 * Example: "2024-03-15T10:30:00Z" → "Mar 15, 2024"
 */
export function formatDate(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

/**
 * Formats a numeric amount as USD currency.
 * Example: 1.5 → "$1.50", 0 → "$0.00"
 */
export function formatCurrency(amount: number): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

/**
 * Formats a due date with relative context.
 * - If overdue: "Overdue (Mar 15, 2024)"
 * - If due today: "Due today"
 * - If due tomorrow: "Due tomorrow"
 * - If due within 7 days: "Due in X days"
 * - Otherwise: formatted date
 */
export function formatDueDate(dateString: string): string {
  const dueDate = new Date(dateString);
  const now = new Date();

  // Normalize to start of day for comparison
  const dueDateStart = new Date(dueDate.getFullYear(), dueDate.getMonth(), dueDate.getDate());
  const nowStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());

  const diffMs = dueDateStart.getTime() - nowStart.getTime();
  const diffDays = Math.round(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays < 0) {
    return `Overdue (${formatDate(dateString)})`;
  }
  if (diffDays === 0) {
    return 'Due today';
  }
  if (diffDays === 1) {
    return 'Due tomorrow';
  }
  if (diffDays <= 7) {
    return `Due in ${diffDays} days`;
  }
  return formatDate(dateString);
}
