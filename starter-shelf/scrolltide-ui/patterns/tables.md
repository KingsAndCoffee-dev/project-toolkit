# Tables

Most of what people do in an application screen happens in a table: scan, sort, compare, find the
odd one out. A good data table is a real `<table>` (screen readers can then announce rows and
columns), aligns numbers so digits line up, sorts from its headers, and stays readable when the
screen is narrow.

```tsx
// src/ui/DataTable.tsx
import { useMemo, useState, type ReactNode } from 'react';
import './data-table.css';

export interface Column<T> {
  key: keyof T & string;
  label: string;
  /** Numbers: right-aligned, tabular figures, sorted as numbers. */
  numeric?: boolean;
  render?: (row: T) => ReactNode;
  /** Hidden below this container width, least important columns first. */
  hideBelow?: number;
}

export interface DataTableProps<T> {
  rows: T[];
  columns: Column<T>[];
  /** What the table is, for screen readers and as its visible title's twin. */
  caption: string;
  rowKey: keyof T & string;
  initialSort?: { key: keyof T & string; dir: 'asc' | 'desc' };
  empty?: ReactNode;
}

export function DataTable<T extends Record<string, unknown>>({ rows, columns, caption, rowKey, initialSort, empty }: DataTableProps<T>) {
  const [sort, setSort] = useState(initialSort ?? null);

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    const dir = sort.dir === 'asc' ? 1 : -1;
    return [...rows].sort((a, b) => {
      const x = a[sort.key];
      const y = b[sort.key];
      if (col?.numeric || (typeof x === 'number' && typeof y === 'number')) return (Number(x) - Number(y)) * dir;
      if (x instanceof Date && y instanceof Date) return (x.getTime() - y.getTime()) * dir;
      return String(x).localeCompare(String(y)) * dir;
    });
  }, [rows, columns, sort]);

  const toggle = (key: keyof T & string) =>
    setSort((s) => (s?.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'desc' }));

  return (
    <div className="ux-table">
      <table>
        <caption className="ux-table__caption">{caption}</caption>
        <thead>
          <tr>
            {columns.map((c) => (
              <th
                key={c.key}
                scope="col"
                className={c.numeric ? 'ux-table__num' : undefined}
                data-hide-below={c.hideBelow}
                aria-sort={sort?.key === c.key ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}
              >
                <button type="button" className="ux-table__sort" onClick={() => toggle(c.key)}>
                  {c.label}
                  <span className="ux-table__arrow" aria-hidden="true">
                    {sort?.key === c.key ? (sort.dir === 'asc' ? '↑' : '↓') : '↕'}
                  </span>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="ux-table__empty">
                {empty ?? 'Nothing here yet.'}
              </td>
            </tr>
          ) : (
            sorted.map((row) => (
              <tr key={String(row[rowKey])}>
                {columns.map((c) => (
                  <td key={c.key} className={c.numeric ? 'ux-table__num' : undefined} data-hide-below={c.hideBelow}>
                    {c.render ? c.render(row) : String(row[c.key])}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
```

```css
/* src/ui/data-table.css */
.ux-table {
  container-type: inline-size;
  overflow-x: auto;
  max-height: 420px;
  border: 1px solid var(--ux-line);
  border-radius: var(--ux-radius);
}

.ux-table table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.ux-table__caption {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.ux-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: var(--ux-surface-2);
  border-bottom: 1px solid var(--ux-line);
  text-align: left;
  font-weight: 400;
}

.ux-table__sort {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 34px;
  padding: 0 12px;
  border: 0;
  background: none;
  cursor: pointer;
  font: 500 11px/1 var(--ux-font-mono);
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ux-ink-3);
}

.ux-table th[aria-sort] .ux-table__sort {
  color: var(--ux-ink);
}

.ux-table__arrow {
  font-family: var(--ux-font);
  opacity: 0.7;
}

.ux-table td {
  padding: 9px 12px;
  border-bottom: 1px solid var(--ux-line);
  color: var(--ux-ink-2);
  white-space: nowrap;
  font-variant-numeric: tabular-nums; /* order numbers and dates line up too, not only amounts */
}

.ux-table tbody tr:last-child td {
  border-bottom: 0;
}

.ux-table tbody tr {
  transition: background 100ms var(--ux-ease-state);
}

.ux-table tbody tr:hover {
  background: var(--ux-surface-2);
}

/* Numbers right-aligned in tabular figures, so digits line up down the column. */
.ux-table__num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.ux-table th.ux-table__num .ux-table__sort {
  flex-direction: row-reverse;
}

.ux-table__empty {
  padding: 32px 12px;
  text-align: center;
  color: var(--ux-ink-3);
}

@container (max-width: 560px) {
  .ux-table [data-hide-below='560'] {
    display: none;
  }
}

@container (max-width: 420px) {
  .ux-table [data-hide-below='420'] {
    display: none;
  }
}
```

## Rules

- **A real `<table>`** with a `<caption>` and `scope="col"` headers. A grid of divs reads as a wall of
  unrelated text to a screen reader.
- **Sort from the header button**, with `aria-sort` on the `<th>`. The first click on a numeric column
  sorts descending (largest first), which is almost always what people want.
- **Numbers right-aligned, `tabular-nums`, same decimals down a column.** Then a glance compares them.
- **Units in the header, not in every cell** where you can: "Amount (USD)".
- **Narrow screens hide the least important columns** (`hideBelow`) before the table scrolls
  sideways; a table that must scroll scrolls inside its own box, never the page.
- **Long text truncates with the full value still available**: `title`, or a row that opens.
- **Empty and loading states are designed** (`states.md`), not a blank box.
