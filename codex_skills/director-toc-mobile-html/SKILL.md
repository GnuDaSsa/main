---
name: director-toc-mobile-html
description: 국장님 일반현황류 HWPX 보고자료에서 목차 항목 하이라이트/책갈피/하이퍼링크를 먼저 완성하고, 한컴으로 PDF 내보내기 후 모바일에서 작동하는 검색형 HTML PDF 뷰어까지 만드는 전체 사이클. "하이라이트 책갈피", "목차 링크", "책갈피완료", "HWPX 목차 자동링크", "PDF 모바일 뷰어", "국장님 보고자료 모바일용 HTML" 요청에 사용.
---

# Director TOC Mobile HTML

This skill is a full-cycle workflow. The HWPX highlight/bookmark stage is mandatory. Do not jump straight to PDF/HTML unless the user explicitly supplies a PDF that is already confirmed as bookmark-complete.

## Required Order

1. Create an isolated work folder and copy the source HWPX. Never overwrite the original.
2. Confirm the copied file is a real ZIP-based HWPX. If not, normalize it with Hancom first.
3. Run the HWPX highlight/bookmark stage.
4. Verify the new HWPX in Hancom: TOC item click, body bookmark jump, optional return link.
5. Export the verified HWPX to PDF with Hancom COM.
6. Generate the mobile HTML PDF viewer from the verified PDF.
7. Generate the single-file HTML delivery copy.
8. Validate the viewer in a real mobile browser viewport.

Output suffixes:

- HWPX after navigation work: `_책갈피완료.hwpx`
- PDF after Hancom export: `_책갈피완료.pdf`
- HTML viewer: `_PDF모바일뷰어.html`
- Single-file delivery: `_PDF모바일뷰어_단일파일.html`

## Stage 1: HWPX Highlight/Bookmark

Use `references/highlight-bookmark.md` and `references/june-8-recovery.md` before editing HWPX navigation. This stage is the "앙꼬"; PDF/HTML is only the delivery wrapper. The June 2 markdown was not the final state; the June 8 recovery notes contain later fixes.

Before changing XML, inspect the source:

```powershell
python "$HOME\.codex\skills\director-toc-mobile-html\scripts\inspect_hwpx_navigation.py" "C:\path\to\source.hwpx"
```

If inspection says the file is not ZIP-based HWPX, normalize it first:

```powershell
python "$HOME\.codex\skills\director-toc-mobile-html\scripts\normalize_to_hwpx.py" "C:\path\to\source.hwpx" -o "C:\path\to\source_정규화.hwpx"
```

Then run inspection again on the normalized file and continue from there.

Core facts:

- HWPX is a ZIP container.
- Body XML is usually `Contents/section*.xml`.
- The visible "highlight" is not always a literal `highlight` tag. It is usually a `charPrIDRef` that points to `Contents/header.xml` character properties.
- Existing yellow highlight candidates are `charPr` entries whose `shadeColor` is not `none`, but the successful prior work mainly inserted bookmark controls at existing title runs.
- Hancom bookmarks are inserted inside a run as:

```xml
<hp:run charPrIDRef="52">
  <hp:ctrl>
    <hp:bookmark name="일반현황" />
  </hp:ctrl>
  <hp:t>󰊱 일반현황</hp:t>
</hp:run>
```

Required HWPX operations:

Mode note:

- For the final mobile HTML PDF viewer workflow, body-side `[목차]` return links are optional and should be off by default because the HTML viewer has its own persistent/searchable TOC panel.
- Enable body-side return links only when the HWPX/PDF itself is a standalone deliverable that needs in-document return navigation.

- Record pre-change bookmark and `HYPERLINK` counts with `inspect_hwpx_navigation.py`.
- Detect the printed TOC block after `목 차`.
- Treat `Ⅰ. 기본현황`, `Ⅱ. 일반현황`, department names, `【각종 현황】`, and `【시설(관련기관) 현황】` as context groups.
- Treat rows shaped like `title + leader line + page number` as leaf links.
- Merge wrapped TOC rows when a long title continues onto the line containing the leader/page number.
- Match leaf TOC items to body heading candidates using normalized title, TOC order, heading style, repeated paragraph/character properties, and page number only as a hint.
- Apply the June 8 correction: use printed TOC page number and body order to avoid matching repeated middle-body headings such as `과별 일반현황`.
- Insert a body `<hp:bookmark>` at the matched heading run.
- Insert or preserve a TOC-side `HYPERLINK` field that jumps to that bookmark.
- If body-side return links are enabled, insert them as 1:1 links targeting the matching TOC item bookmark, not only the first TOC page.
- Repack as a new HWPX and inspect in Hancom.
- Record post-change bookmark and `HYPERLINK` counts and compare them with the source.

For a reusable HTML-only program that performs the HWPX TOC/bookmark stage in the browser, copy or open:

```powershell
"$HOME\.codex\skills\director-toc-mobile-html\assets\general_status_bookmarker.html"
```

This is the preferred general-purpose tool for ordinary "일반현황" HWPX files. It keeps all processing local, supports ZIP-based HWPX only, and gives a clear error when a file is actually HWP/OLE despite the `.hwpx` extension.

The original June 8 offline tool is preserved here for reference:

```powershell
"$HOME\.codex\skills\director-toc-mobile-html\assets\hwpx_toc_bookmarker_offline.html"
```

Both tools are browser-based implementations for reading HWPX ZIP/XML locally and writing `_책갈피완료.hwpx`.

## Stage 2: PDF Export

Only export after Stage 1 is verified or explicitly skipped by the user.

Use the bundled Hancom COM exporter on Windows:

```powershell
python "$HOME\.codex\skills\director-toc-mobile-html\scripts\export_hwpx_to_pdf.py" "C:\path\to\*_책갈피완료.hwpx"
```

The known working action inside the script is `FileSaveAsPdf`:

```python
hwp.HAction.GetDefault("FileSaveAsPdf", hwp.HParameterSet.HFileOpenSave.HSet)
hwp.HParameterSet.HFileOpenSave.filename = str(pdf_path)
hwp.HParameterSet.HFileOpenSave.Format = "PDF"
hwp.HAction.Execute("FileSaveAsPdf", hwp.HParameterSet.HFileOpenSave.HSet)
```

If COM hangs, do not keep waiting silently. Report that the HWPX stage is separate and ask for a manual PDF export only if automation is blocked.

## Stage 3: Mobile HTML Viewer

Use the bundled PDF renderer:

```powershell
python "$HOME\.codex\skills\director-toc-mobile-html\scripts\pdf_to_mobile_viewer.py" "C:\path\to\bookmarked.pdf"
```

Then create the single-file delivery copy:

```powershell
python "$HOME\.codex\skills\director-toc-mobile-html\scripts\embed_html_images.py" "C:\path\to\*_PDF모바일뷰어.html"
```

Viewer requirements:

- Render PDF pages as images to preserve layout.
- Use PDF outline/bookmarks for page targets when available.
- Build a hierarchical TOC from the PDF TOC pages when possible.
- Show a large circular `목차` button at top-right.
- Include TOC search with visible result count.
- Let TOC item clicks jump to `#page-N`.
- Work as a single local HTML file on mobile.

## Validation

HWPX validation:

- Open the `_책갈피완료.hwpx` in Hancom.
- Click several TOC items from different groups.
- Confirm jumps land at the intended body headings.
- Confirm the visible title/highlight styling was not damaged.
- Confirm optional `[목차]` return links go back to the matching TOC item.

PDF validation:

- Confirm the PDF exports from the verified HWPX.
- Confirm page count is plausible and visual layout is intact.
- Confirm PDF bookmarks exist if Hancom preserved them.

HTML validation:

- Mobile viewport around `390 x 844`.
- Confirm the TOC button is visible and about `116 x 116`.
- Confirm clicking the button opens the TOC panel.
- Confirm typing a search term filters the list and shows a result count.
- Confirm first TOC item changes the hash to a page anchor such as `#page-9`.
- Confirm the TOC panel closes after item navigation.
- Confirm the target page image loads.

For iPhone delivery, tell the user:

- HTML can open on iPhone, but Files/Kakao preview may restrict interaction.
- Use Safari/Chrome directly via share/open-in-browser when preview interaction fails.
