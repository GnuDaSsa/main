# June 8 Recovery Notes

Use this together with `highlight-bookmark.md`. The June 2 markdown was not the final state. A later Codex session on 2026-06-08 continued the work and produced the final checked artifacts.

## Source Evidence

- Codex session: `C:\Users\Owner\.codex\sessions\2026\06\08\rollout-2026-06-08T11-44-50-019ea51e-5951-7593-b1fb-447ffe7e586e.jsonl`
- Early record: `C:\Users\Owner\Desktop\사진우\92. 개인\여기저기 미션\260602 국장님 미션\한글파일_하이라이트_책갈피_진행기록.md`, modified `2026-06-02 13:50:33`
- Final HWPX in mission folder: `AI혁신국_일반현황_260531_책갈피완료_최종검수본_수정.hwpx`, modified `2026-06-08 16:52:51`
- Final PDF in mission folder: `AI혁신국_일반현황_260531_책갈피완료_최종검수본_수정.pdf`, modified `2026-06-08 16:43:28`
- Offline tool: `hwpx_toc_bookmarker_offline.html`, modified `2026-06-08 16:32:55`

## June 8 Artifact Timeline

Observed in `C:\Users\Owner\Downloads`:

- `AI혁신국_일반현황_260531.hwpx`, `2026-06-08 08:51:08`
- `AI혁신국_일반현황_260531 (1)_책갈피완료.hwpx`, `2026-06-08 11:45:50`
- `_책갈피완료 (1).hwpx`, `2026-06-08 12:56:38`
- `_책갈피완료 (2).hwpx`, `2026-06-08 15:00:41`
- `_책갈피완료 (3).hwpx`, `2026-06-08 15:11:37`
- `_책갈피완료 (4).hwpx`, `2026-06-08 15:28:38`
- `_책갈피완료 (5).hwpx`, `2026-06-08 15:44:58`
- `_책갈피완료_검수본.hwpx`, `2026-06-08 16:21:16`
- `_책갈피완료_검수본2.hwpx`, `2026-06-08 16:24:28`
- `_책갈피완료_검수본3.hwpx`, `2026-06-08 16:25:52`
- `_책갈피완료_최종검수본.hwpx`, `2026-06-08 16:27:34`
- `_책갈피완료_최종검수본_수정.pdf`, `2026-06-08 16:43:28`
- `_책갈피완료_최종검수본_수정.hwpx`, `2026-06-08 16:52:51`

Conclusion: the final method was iterated on June 8 after the June 2 markdown.

## Corrections Discovered on June 8

1. Avoid matching middle-body repeated headings.
   - The tool had matched repeated `과별 일반현황`-style headings in the body.
   - Fix: use printed TOC page number and body order as cross-checks instead of title-only matching.

2. Use TOC page number in scoring.
   - The session explicitly found that the existing logic used title/order/similarity but not enough page-number cross-checking.
   - Add a page-distance or estimated-page penalty/bonus when choosing among candidates.

3. Use 1:1 return targets when body return links are enabled.
   - For the final mobile HTML PDF viewer, body `[목차]` return links are optional because the HTML viewer has its own TOC panel.
   - If body return links are enabled for standalone HWPX/PDF delivery, they should go to the exact TOC item that launched the jump.
   - Do not only return to the first `목차` bookmark.
   - Create `toc_<safe_id>` bookmarks at TOC leaf items and link body return links to those.

4. Preserve text styling.
   - A manual example in `AI혁신국_일반현황_260531 (1) - 복사본.hwpx` showed that the safest method was to keep visible text and styles unchanged, only adding bookmark/link controls.

5. Distinguish link color from document corruption.
   - Hancom may show clicked `HYPERLINK` text in visited-link magenta even when XML `charPr` is black.
   - This is Hancom rendering/environment behavior, not necessarily a document text-style defect.
   - Do not try to fix this by changing visible text styling unless there is a real XML style regression.

## Offline Tool Logic Seen on June 8

The final `hwpx_toc_bookmarker_offline.html` contains these relevant concepts:

- `parseTocItemLine`
- `normalizeTitle`
- Levenshtein title similarity
- `detectTocItems`
- `matchTocItems`
- `hyperlinkBeginRun`
- `fieldEnd`
- `addBookmarkToParagraph`
- existing `HYPERLINK` detection and preservation
- TOC item and body target matching based on title, page, existing hyperlink, and order

Use this asset as the concrete source of truth when implementing or porting the algorithm:

`C:\Users\Owner\.codex\skills\director-toc-mobile-html\assets\hwpx_toc_bookmarker_offline.html`

## Skill Implication

When asked to process a new general-status HWP/HWPX file:

1. Do not rely only on `한글파일_하이라이트_책갈피_진행기록.md`.
2. Include the June 8 recovery notes.
3. Prefer the June 8 offline tool and final checked artifacts as the practical baseline.
4. Preserve the June 8 corrections: page cross-check, optional 1:1 return links when enabled, style preservation, and visited-link color caveat.
