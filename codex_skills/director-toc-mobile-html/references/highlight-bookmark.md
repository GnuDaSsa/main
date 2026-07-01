# Highlight Bookmark Workflow

This reference captures the prior successful HWPX highlight/bookmark work. Use it before PDF export.

## What Actually Changed

The successful file did not mainly add a new visible highlight style. It inserted Hancom bookmark controls into existing heading runs.

Known HWPX bookmark pattern:

```xml
<hp:run charPrIDRef="52">
  <hp:ctrl>
    <hp:bookmark name="일반현황" />
  </hp:ctrl>
  <hp:t>󰊱 일반현황</hp:t>
</hp:run>
```

Observed facts from the prior record:

- The backup had 1 bookmark tag; the worked copy had 6.
- The main delta was in `Contents/section0.xml` and `Preview/PrvText.txt`.
- `Contents/header.xml` character-property counts were unchanged.
- Yellow highlight-like styles were represented by `charPr` entries with `shadeColor` values such as `#FFFF00`.
- The heading run that received a bookmark used an existing title style, for example `charPrIDRef="52"`.

Conclusion: do not search for a literal `highlight` tag as the main mechanism. Identify heading/highlight candidate runs through `charPrIDRef`, then insert bookmarks and hyperlink fields around the existing text.

## TOC Detection

Scan `Contents/section*.xml` text in document order.

Start after the printed `목 차` paragraph.

Treat these as context, not leaf links:

- `Ⅰ. 기본현황`
- `Ⅱ. 일반현황`
- department names such as `공통`, `미래산업과`, `AI반도체과`, `국제협력과`, `기업혁신과`, `스마트도시과`
- bracket group labels such as `【각종 현황】`, `【시설(관련기관) 현황】`

Treat these as leaf links:

- `1. 기구 및 인력 ---------------------------------------------- 7`
- `❍ KAIST 성남 AI교육연구시설---------------------------------- 98`
- any title-like text followed by a leader line and a page number

For wrapped TOC rows:

- If a long title line has no page number and the next line has leader/page number, merge them.
- Allow long item names up to roughly 180 characters before rejecting them.
- Do not merge an upper-level context line into a leaf item.

## Body Matching

Do not recalculate Hancom page numbers from XML. Use printed TOC page numbers only as hints.

Normalize titles before matching:

- remove leading bullets and numbering,
- remove leader lines,
- remove trailing page numbers,
- ignore whitespace, brackets, and minor punctuation,
- allow small wording variations such as `위원회` vs `위원`.

Candidate priority:

1. Exact normalized title match after the TOC block.
2. Similar title match with edit-distance or containment.
3. Candidate appears in the same order as the TOC item.
4. Candidate has repeated heading-like `paraPrIDRef` or `charPrIDRef`.
5. Candidate is not a table-cell fragment or a too-short repeated label.

When duplicate titles exist, prefer the candidate consistent with TOC order and heading style. Do not pick a random first substring match.

## XML Insertion

For each matched body heading:

1. Generate a safe bookmark name from the TOC title.
2. Insert `<hp:ctrl><hp:bookmark name="..."/></hp:ctrl>` inside the matched `hp:run`, before the heading text.
3. Preserve the existing `charPrIDRef`, `paraPrIDRef`, and text.
4. Avoid adding duplicate bookmarks if one already exists for the same target.

For each TOC leaf:

1. Preserve existing visible TOC text and leader/page number.
2. Wrap the TOC item text or update the existing field with a `HYPERLINK` target pointing to the body bookmark.
3. If creating return links, add a separate bookmark to the TOC leaf itself, such as `toc_<safe_id>`.
4. Body `[목차]` return links should target the matching TOC leaf bookmark, not only a generic `목차` bookmark.

## Repack Safety

- Preserve the original HWPX.
- Write a new `_책갈피완료.hwpx`.
- Preserve original ZIP entries and compression method where possible.
- If using a browser/offline tool that repacks all entries, expect larger file size and verify in Hancom because Hancom may warn about unusual packaging.
- Update `Preview/PrvText.txt` only if the tool intentionally regenerates it. Navigation correctness lives in `Contents/section*.xml`.

## Required Checks

Before moving to PDF:

- Count bookmarks before and after.
- Count `HYPERLINK` fields before and after.
- Produce a match report: TOC title, printed page, matched section file, match confidence, bookmark name.
- Flag unmatched or low-confidence items instead of silently skipping them.
- Open the output in Hancom and manually test at least:
  - first TOC item,
  - one middle TOC item,
  - one late TOC item,
  - one item with parentheses or a long title,
  - optional `[목차]` return link.

Only after this stage passes should the workflow export PDF and build the mobile HTML viewer.
