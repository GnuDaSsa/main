# Director TOC Mobile HTML Design System

## Product Read

Standalone public-sector document utility for repeat office work. The interface should feel quiet, reliable, and task-focused.

## Tokens

- Color: use the CSS custom properties already defined in the HTML (`--bg`, `--panel`, `--ink`, `--muted`, `--line`, `--brand`, `--brand-dark`, `--warn`).
- Radius: use `8px` for panels and controls, `6px` for compact controls.
- Spacing: use the existing 4px-based scale already present in the file.
- Typography: system sans-serif, compact headings, readable tabular result rows.

## Components

- Header: title plus status pill.
- File panel: one drop target, option checkboxes, primary and secondary actions, file metadata.
- Result panel: fixed metric tiles and a table for detected TOC/body matches.
- Log panel: monospace log with preserved line breaks.

## Interaction Rules

- The program must work as a single local HTML file without server upload.
- Error states must appear in the log area as plain Korean text.
- Do not add decorative imagery, gradients, or marketing sections.
- Preserve compact density; this is an operations tool, not a landing page.
