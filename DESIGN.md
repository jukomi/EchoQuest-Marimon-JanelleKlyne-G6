# EchoQuest Design System

EchoQuest uses a **Minimalist Academic** visual language built on Bootstrap 5.3 with one custom stylesheet ([static/css/echoquest.css](static/css/echoquest.css)). It is designed for CIT-U students (often on entry-level phones) and campus administrators who need clear numbers, fast logging, and readable tables.

## 1. Color Palette & Contrast

All text and interactive pairings meet WCAG 2.1 AA (`>= 4.5:1` for normal text).

### Light Mode (`data-bs-theme="light"`)
| Token | Hex | Usage | Verified Contrast |
|---|---|---|---|
| `--eq-primary` | `#283618` | Primary buttons, active nav, brand panels | `12.87:1` with `#ffffff` |
| `--eq-primary-hover` | `#1d2711` | Primary button hover/focus | `15.5:1` with `#ffffff` |
| `--eq-primary-soft` | `#eef2e8` | Icon badges, sachet pills, hover tints | `11.34:1` with `#283618` |
| `--eq-accent-light` | `#b5d976` | Eyebrow labels & icons on `#283618` surfaces | `8.06:1` on `#283618` |
| `--eq-bg` | `#f6f7f8` | Page background canvas | — |
| `--eq-surface` | `#ffffff` | Cards, panels, sidebar, inputs | — |
| `--eq-ink` | `#0f172a` | Primary text and numeric KPIs | `17.85:1` on `#ffffff` |
| `--eq-muted` | `#526071` | Secondary labels, captions, table headers | `6.38:1` on `#ffffff`, `5.95:1` on `#f6f7f8` |
| `--eq-border` | `#e2e8f0` | Section dividers and table borders | — |
| `--eq-border-strong` | `#cbd5e1` | Form input and outline button borders | — |
| `--eq-danger` | `#b91c1c` | Validation errors and destructive actions | `6.47:1` on `#ffffff` |

### Night Mode (`data-bs-theme="dark"`, persisted in `localStorage`)
| Token | Hex | Usage | Verified Contrast |
|---|---|---|---|
| `--eq-primary` | `#4b682c` | Primary buttons in dark mode | `6.33:1` with `#ffffff` |
| `--eq-accent-light` | `#b5d976` | Positive metrics, active tabs, icons | `10.50:1` on `#1a1f18` |
| `--eq-bg` | `#111510` | Page background canvas | — |
| `--eq-surface` | `#1a1f18` | Cards, panels, sidebar | — |
| `--eq-ink` | `#f1f5ef` | Primary text | `15.20:1` on `#1a1f18` |
| `--eq-muted` | `#a1ad9d` | Secondary labels and headers | `7.17:1` on `#1a1f18` |
| `--eq-danger` | `#f87171` | Validation errors in dark mode | `6.06:1` on `#1a1f18` |

## 2. Typography
- **Font family**: `Inter`, falling back to system UI sans-serif (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`).
- **Numeric alignment**: `font-variant-numeric: tabular-nums` is applied to KPI cards, tables, and impact bubbles so decimal values align vertically.
- **Scale**:
  - Page title (`.eq-page-title`): `1.55rem`, weight `700`, letter-spacing `-0.025em`.
  - Section/panel title (`.eq-panel-title`): `1rem`, weight `600`.
  - KPI value (`.eq-stat-value`): `1.9rem`, weight `700`.
  - Eyebrow / table headers: `0.74rem–0.76rem`, weight `600`, uppercase, `+0.05em–0.07em` tracking.
  - Body / inputs: `0.88rem–0.92rem`.

## 3. Spacing, Elevation & Radii
- **Cards & Panels** (`.eq-stat-card`, `.eq-panel`, `.card`): Borderless (`border: none`) with subtle elevation (`0 2px 10px rgba(15, 23, 42, 0.04)` in light mode, `0 4px 16px rgba(0, 0, 0, 0.28)` in dark mode) and `12px` radius (`14px` for split auth card and profile hero).
- **Inputs & Buttons**: `8px` radius, `0.58rem 0.85rem` input padding, focus ring `0 0 0 3px rgba(40, 54, 24, 0.14)`.
- **Pills & Progress Bars**: Full pill radius (`999px`).

## 4. Layout & Responsive Breakpoints
- **Desktop (`>= 992px`)**: Sticky `248px` left sidebar (`.eq-sidebar`) + centered main canvas (`max-width: 1120px`).
- **Tablet & Mobile (`< 992px`)**: Top bar with logo, Night Mode toggle, and Bootstrap Offcanvas drawer (`#eqMobileSidebar`).
- **Small Phones (`< 480px`, tested down to `360px`)**: Quick-action grid switches from 4 columns to 2 columns; all data tables sit inside `.table-responsive`; logged-out navbar wraps cleanly.

## 5. Component & Content Rules
- **Logos**: `logo-dark.png` in light mode and `logo-light.png` in dark mode, auto-swapped via `[data-bs-theme="dark"]`.
- **Category Pills**: Always carry text labels alongside color (`.eq-pill-sachet` for Sachet Plastic, `.eq-pill-transport` for Public Transport).
- **Forms**: Styled consistently via `StyledFormMixin` (`form-control`, `form-select`, `form-check-input`), visible `<label>` elements, inline `.eq-field-error` messages, and server-side validation.
- **Data Integrity**: Dashboards display live database aggregates only—no placeholder stats, decorative status dots, or emoji decoration.
- **Copy**: Plain, specific Philippine/Cebu campus language (e.g., Cebu BRT, Jeepney, Sachet-Free Week).
