# Halika Design System

Calm and light for the people who organize and attend, loud only where it helps: event covers and door results. The layout follows Luma's patterns (one event page, inline registration, timeline dashboard, tabbed manage page), but the look is Halika's own.

## Color

Light warm-grey ground, white surfaces, near-black ink, one accent. Color lives in event covers and status, not in the UI chrome.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#f3f2ef` | Page ground |
| `--surface` | `#ffffff` | Cards, inputs |
| `--surface-2` | `#f8f7f5` | Card headers, read-only fields |
| `--ink` | `#19181d` | Text, primary buttons |
| `--ink-2` | `#5d5a63` | Secondary text |
| `--ink-3` | `#6f6c75` | Placeholders (AA on white) |
| `--line` / `--line-strong` | `#e4e2dd` / `#cfccc5` | Dividers / input borders |
| `--accent` | `#c8255a` | Focus ring, selection, date on cards, hero emphasis |
| `--ok` / `--warn` / `--bad` | `#116a3e` / `#8f5600` / `#c22f2f` | Status text (each has a `-soft` tint) |

**Cover tones** (generated covers when no image is given; the host picks one, otherwise it is derived from the slug):
Mango `#ffb21e`, Ube `#6a48d7`, Kalamansi `#c3e541`, Dagat `#0e5b62`, Gumamela `#e2386c`, Uling `#232026`, each with its own ink color.

**Door (check-in) theme:** `.door` switches to dark (`#121115` ground) because staff scan in dim venues. Result screens fill the whole screen: green `#12804a` checked in, amber `#e0a21a` already, red `#c42d2d` invalid.

## Type

- Display: **Bricolage Grotesque** (self-hosted, variable). Headings, wordmark, cover titles, big numbers. Weights 700–800, tracking -0.02 to -0.04em.
- Body/UI: **Hanken Grotesk** (self-hosted, variable). 16px base, inputs at least 16px.
- Numbers in tables, PINs and counters use `font-variant-numeric: tabular-nums`.

## Shape and depth

- Radius: inputs 10px, cards 18px, covers 14px, buttons and pills fully rounded.
- Cards use a 1px border and no shadow. Shadows (`--shadow-float`) are only for things that float: the ticket, toasts and the landing demo.

## Components

- **Generated cover** (`.cover.cover-gen.tone-N`): event name set big in display type, date tag, one ring and one dot. Sized with container query units so it works from 72px thumbnails to full width.
- **Info row**: a 44px tile (calendar tile with month band, or icon) plus a two-line label.
- **Registration card**: grey header with remaining spots, four fields, full-width primary button. Closed states (full, ended, draft, archived) replace the form with an icon and an explanation.
- **Ticket**: cover, details, perforated divider, QR. Enters once with a blur and rise (700ms ease-out expo).
- **Segmented control** (`.seg`): dashboard filters and the in-person/online switch.
- **Tab bar** (`.tabbar`): the manage page (Overview, Guests, Edit event). The selected tab has an ink underline.
- **Toast**: a dark pill at the bottom center.
- **Icons**: one SVG sprite (`/static/img/icons.svg`), 1.75 stroke.

## Motion

One deliberate animation per surface: the ticket reveal and the check-in result screen (with a draining bar that shows when it will close). Everything else is a short hover or press transition. All motion respects `prefers-reduced-motion`.
