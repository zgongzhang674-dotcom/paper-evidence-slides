# Review the final saved deck

Use original source and final rendering side by side. This checklist is an inspection method, not a numerical score or substitute for the platform's gold standard.

## Scientific and narrative review

1. State the paper's question and contribution in one sentence, then read the slide titles in order. Does that sequence establish the same contribution with its evidence and limits?
2. For each slide, verify the claim and every number against the original page/table/figure, including panel letters, row labels, units, sign, uncertainty, population, baseline and evaluation condition. Check both sides of a comparison.
3. Confirm that original results, related-work results, schematic arrows and hypotheses have distinct wording. Preserve non-significant or negative results when they constrain the conclusion. A schematic must not imply measurements.
4. Validate source identity: source PDF hash, physical page versus printed page, caption, table/figure numbering and quote. For a crop inspect all edges, scales, legend keys and panels, including any caption qualifications outside the crop.
5. Open the saved native notes. They should explain the slide, its conditions and transition, not simply read out its text. Notes may carry detail but cannot hide a caveat that reverses the visible claim.
6. Check slide count, audience, language, pacing, required sections and full-source coverage. Missing supplementary material or unreadable pages remain explicit uncertainties.

## Template, editability and rendering review

1. Compare every slide with its selected template role. Required masters/layouts/themes, dimensions, logo, footer, title style and page numbering must survive. Byte preservation alone does not prove visual fidelity.
2. Review every PNG at readable size: overflow, crowding, clipping, overlap, missing glyphs, line breaks, label size, contrast and source figure quality. Contact sheets help flow but do not replace individual inspection.
3. Look for unfilled template example text and placeholders. A template that carries unrelated scientific sample content must not leave that content on newly authored slides.
4. Confirm native text and table objects in the saved package. If a chart/diagram/equation is explicitly required editable, verify those native objects and their backing data. A picture of a table is not a native table; a fully rasterized slide is not an editable presentation.
5. For an edit, compare original and modified deck. Verify all requested changes and retained slides. Changes to a shared master affect multiple slides. Preserve unrelated content, source credit and notes as required.
6. Open the final PPTX in the target application if available. Record exactly which renderer/application/version was tested. LibreOffice PDF export does not certify PowerPoint playback. Verify PDF page count and the PNG list against actual slide order, and ensure the preview hash matches the last saved deck.
7. Check font resolution and actual rendered CJK, symbols, superscripts and minus signs. Record permitted substitutions and distinguish missing unused theme fonts from missing used fonts.

## Compact review record

Write facts observed after inspection, for example:

```json
{
  "deck_sha256":"ACTUAL HASH",
  "reviewed_slides":[{"slide":1,"source_check":"actual citation verified or exact limitation","visual_check":"actual observation","editable_objects":"actual object kinds","issues":[]}],
  "revisions":[{"slide":1,"issue":"actual issue","fix":"actual fix","rerendered":true}],
  "target_application":"actual software and version, or unavailable",
  "unresolved":[],
  "status":"complete or partial based on actual contract"
}
```

Do not prefill successful review results. If an important issue remains, save an honest partial result with affected slides and deliverables. Mechanical validity, scientific correctness, visual quality and official score are separate claims.

## Compare actual academic artifacts

If comparable public materials or author slides are available, inspect their actual pages alongside the final rendered pages. Prefer the same paper and comparable page roles (problem, mechanism, main result). Record the exact source URL and physical page. A tool README, paper abstract or successful render is not a visual-quality comparison. Do not replace required case evidence or template style with the comparator's content or branding.

Check the following on the actual pages: whether a mechanism can be followed through a diagram; whether the result has a clear focal point; readable plot labels at presentation scale; accurate units and evaluation conditions; useful rather than redundant table/plot combinations; and visible source credit. Use source-derived diagrams or figures only when the source supports the arrows and relationships. Do not invent a mechanism to fill blank space. New schematics require source-grounded validation.

Use qualitative findings when templates, audiences or content differ. Even a famous author's deck may have a truncated bar axis, rounded values or small text: retain the useful communication idea without copying a misleading or unsuitable choice. Preserve original numerical precision when appropriate, and explain transformations.

Record concrete differences, corrections and remaining limits. A source crop retains provenance but its rasterized labels may remain less clear or editable than a well-drawn native diagram. If comparator access is unavailable, report that limitation honestly and perform the source/template review. Do not spend the runtime budget browsing broadly at the expense of the actual output contract.

## Reproducibility

Rebuild from the saved plan with the same template/source hashes and recorded software. The helper uses fixed ZIP timestamps for reproducibility. Compare slide order, text, evidence, template parts and rendered layout; some renderers include volatile PDF metadata, so identical PDF bytes are not required. For any baseline comparison use the same source, template, audience, page cap and software, and distinguish automated counts from human/Agent judgments. Do not infer official quality/efficiency improvement from a successful smoke test.
