# Workflow Notes

## Prior Local Record

Basis: `한글파일_하이라이트_책갈피_진행기록.md` from the 2026-06-02 director report workflow.

The important finding was that the meaningful change was not a highlight style change. The successful HWPX work inserted bookmark/link controls around existing title runs. Highlight-like visual styles were represented through `charPrIDRef` references in `Contents/header.xml`.

## HWPX Cycle

1. Copy the source HWPX before editing.
2. Inspect ZIP entries:
   - `Contents/header.xml`
   - `Contents/section*.xml`
   - `Preview/PrvText.txt`
   - `Contents/content.hpf`
3. Detect TOC block after `목 차`.
4. Treat section headings such as `Ⅰ. 기본현황`, `Ⅱ. 일반현황`, department names, and `【각종 현황】` as context, not leaf links.
5. Treat lines like `1. 기구 및 인력 ---- 7` or `❍ KAIST 성남 AI교육연구시설 ---- 98` as link items.
6. Use title text, page number, order, and style repetition together to match body headings.
7. Insert a bookmark at the body heading.
8. Insert a HYPERLINK field around the TOC item.
9. Optionally insert a `[목차]` return link near body headings.
10. Repack as a new HWPX and verify in Hancom.

## PDF Cycle

After HWPX navigation is validated, export to PDF and use the PDF as the mobile source of truth.

Reason:

- PDF preserves the exact visual layout.
- Mobile browsers handle image pages more predictably than HWPX internals.
- HTML only needs to provide navigation UI.

Use PyMuPDF to:

- extract PDF outline/bookmarks,
- render pages to WebP,
- create `section#page-N` anchors,
- build a TOC overlay,
- produce a single-file HTML for delivery when needed.

## Mobile UI Rules

- Put the TOC button at top-right to avoid bottom share buttons.
- Use a large circular button, currently `116 x 116`.
- Prefer anchor/CSS `:target` behavior over `dialog.showModal()` for iPhone compatibility.
- Use a single HTML file for final delivery when possible.
- If image paths break only in a web/server preview, verify the single-file version before treating it as a conversion bug.

## Known Mobile Caveat

iPhone Files/Kakao previews may not behave like Safari. If the TOC does not respond in preview, use share/open in Safari or Chrome. Android Chrome/Samsung Internet is usually more permissive for local HTML interactions.
