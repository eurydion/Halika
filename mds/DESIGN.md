# Halika — Design System

> **Superseded (2026-12-03).** The current design system is in `/DESIGN.md` at the project root. This file is kept for history.

Simple. Black and white. Minimalist. Calm and fast to use, especially on a phone at a busy door.

## Palette (only these)

| Token | Value | Use |
|---|---|---|
| `--black` | `#000000` | Text, borders, primary buttons |
| `--white` | `#FFFFFF` | Background, text on black |
| `--gray-100` | `#F5F5F5` | Subtle surfaces (optional) |
| `--gray-500` | `#6B6B6B` | Secondary text, hints |
| `--gray-300` | `#D4D4D4` | Hairline dividers, disabled |

No other colors. Not even for errors or success: communicate state with **words, weight and icons made of text/borders**, not color. (Error: bold black text with a heavy left border. Success: inverted black block with white text.)

## Typography

- **Body / UI / labels / inputs:** Inter (400, 500, 600)
- **Headings and the wordmark "Halika":** Fredoka One

Load via Google Fonts:

```html
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fredoka+One&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
```

```css
:root { --font-body: 'Inter', system-ui, sans-serif; --font-head: 'Fredoka One', 'Fredoka', 'Inter', sans-serif; }
h1, h2, h3, .wordmark { font-family: var(--font-head); font-weight: 400; letter-spacing: 0; }
body { font-family: var(--font-body); }
```

Note: Fredoka One has only one weight (400). Do not apply bold to it. If Google Fonts is unreachable, fall back to Inter.

Scale: h1 40px, h2 28px, body 16px, small 14px. Line height 1.5. Inputs must be at least 16px (prevents iOS zoom).

## Layout

- Single centered column, max width 480px for forms, 720px for admin/lists.
- Generous whitespace: 24px between fields, 48px between sections.
- Mobile first. Tap targets at least 48px tall.
- Header: the word **Halika** in Fredoka One, left aligned, nothing else.
- Footer: one small gray line (event name and date from `.env`).

## Components

- **Input:** white background, 1px black border, 0 radius or 4px max, 14px padding. Focus: 2px black outline, no glow. Label sits above, Inter 500, 14px.
- **Primary button:** black background, white text, full width on mobile, 14px padding, Inter 600. Hover/active: invert (white background, black text, 1px black border). Disabled: gray-300 background, gray-500 text.
- **Secondary button:** white background, 1px black border, black text.
- **Error message:** below the field, 14px, black, bold, with `—` prefix. Field border becomes 2px.
- **Result card (check-in):** full-width block. *Success* = black background, white text, large Fredoka One status word. *Already checked in / Invalid* = white background, 3px black border, large Fredoka One status word.
- **Table (admin):** 1px black top and bottom rules, gray-300 row dividers, no zebra stripes.

## Rules

- No shadows, gradients, images, illustrations or emoji.
- Radius 0–4px everywhere.
- Motion: none, except a 100ms opacity transition on buttons.
- The QR code itself is black on white with a 4-module quiet zone. Never recolor or style it.
- Accessible: contrast is inherently high; keep visible focus states, labels on every input, `lang="en"`, and `aria-live="polite"` on result messages.

## Email styling

Same rules: white background, black text, Fredoka One fallback to Georgia/Arial in email clients that block web fonts (use `font-family: 'Inter', Arial, sans-serif` and for the title `'Fredoka One', Arial Rounded MT Bold, Arial, sans-serif`). Inline CSS only. Max width 480px. QR image centered, 240px.
