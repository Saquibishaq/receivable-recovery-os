# Design System — Receivable Recovery OS

## Visual Direction
Editorial minimalism — a quiet, precise financial operations instrument. Warm porcelain canvas, crisp white flat surfaces, 1px subtle borders, deep ink typography, restrained dark teal primary action, generous whitespace, tabular numerals.

## Color Tokens
| Token | Hex | Usage |
| --- | --- | --- |
| `--canvas` | `#F7F8F6` | Application background |
| `--surface` | `#FFFFFF` | Cards, tables, menus, drawers |
| `--ink` | `#17212B` | Primary text & headings |
| `--muted` | `#66727D` | Secondary text, labels, metadata |
| `--border` | `#E2E7E5` | 1px dividers & outlines |
| `--primary` | `#1E6A62` | Primary actions, active nav, focus rings |
| `--primary-subtle` | `#EAF2F0` | Quiet selected / informational fill |
| `--warning` | `#A96B20` | Due soon / needs review |
| `--warning-subtle` | `#FBF4EA` | Warning badge fill |
| `--danger` | `#B54747` | Overdue critical / error / destructive |
| `--danger-subtle` | `#FBECEC` | Danger badge fill |
| `--success` | `#2F765D` | Confirmed / paid / complete |
| `--success-subtle` | `#EAF5F0` | Success badge fill |

## Typography
- **Font:** `Inter` / `Geist` (`next/font/google`) with `font-variant-numeric: tabular-nums` on all money, dates, percentages, and counts.
- **Scale:** Page title `22px / 600`, Section title `16px / 600`, Body `14px / 400`, Compact table/meta `13px / 400`, Label/overline `11px / 500` uppercase tracked.

## Spacing & Motion
- 8px spacing rhythm, consistent page gutters, max readable container width (`1400px`).
- Mostly flat surfaces; `1px solid var(--border)` over heavy shadows. Consistent `6px–8px` radii.
- Motion: `120–180ms ease-out` for drawers, hover states, and transitions. Respect `prefers-reduced-motion`.
- Iconography: **Lucide Icons** only. No emoji in product UI.
- Status badges always pair **text + icon/dot**, never color alone.
