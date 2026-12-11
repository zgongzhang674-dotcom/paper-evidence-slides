# Plan format and command interface

The Agent authors this plan after reading actual case files. There is no fixed scientific answer or fixed slide count. Paths are relative to the plan file or absolute. Output paths in the official result must refer to `/app/output` artifacts, not to paths on the author's machine.

```json
{
  "case_id": "COPY_ACTUAL_CASE_ID",
  "template": "/input/actual-template-or-starting-deck.pptx",
  "mode": "new",
  "deck_name": "presentation.pptx",
  "style": {"font": "ACTUAL_TEMPLATE_FONT", "color": "172B4D"},
  "constraints": {"exact_slides": 1, "talk_minutes": 1},
  "sources": [{"id": "P", "path": "/input/actual-source.pdf", "kind": "paper"}],
  "evidence": [{
    "id": "E1", "source_id": "P", "page": 4,
    "printed_page": "123", "locator": "Table 2, row Method A, column latency",
    "quote": "SHORT EXACT SOURCE TEXT WITH THE MEASUREMENT",
    "kind": "paper_result", "conditions": "COPY RELEVANT CONDITIONS"
  }],
  "slides": [{
    "source_slide": 2, "role": "results", "claim": "SUPPORTED PAGE CLAIM",
    "evidence": ["E1"],
    "replace": [{"id": 2, "text": "SUPPORTED PAGE CLAIM"}],
    "remove": [3],
    "elements": [{"type": "text", "name": "Body", "text": "CONCISE SUPPORTED POINT", "box": [0.6, 1.6, 10, 2], "size": 22}],
    "notes": "Interpret the comparison, identify a condition, explain a likely question using the source.",
    "transition": "Connect this finding to the next question.",
    "seconds": 50,
    "uncertainty": [],
    "change_reason": "Fit the required audience and preserve the stated evidence."
  }],
  "uncertainty": []
}
```

This is interface syntax with placeholders, not usable source content. Replace all placeholders, indices, measurements, IDs, coordinates and constraints from actual inspection. `exact_slides` and `max_slides` are optional alternatives; never invent a fixed count that conflicts with the task. Fonts/colors apply to added objects; replacement text inherits existing formatting unless overridden. Use template values, not the illustrative defaults above.

## Source and evidence fields

- `sources`: unique id, actual path, kind and optional expected sha256. The builder checks or fills the hash.
- `page`: physical PDF page, **1-based**. Use `printed_page` additionally for printed numbering. For plain UTF-8 text, use `lines:[start,end]` (inclusive, 1-based) and `locator` naming the section.
- `quote`: a short exact source passage, including the numeric value/units where relevant. It must be found on the declared page or line range. Do not copy entire copyrighted paragraphs unnecessarily.
- `bbox_points`: optional [x0,y0,x1,y1] on the original PDF. It records the source crop, not a slide placement rectangle. Use the crop sidecar to preserve the transformation.
- Optional `kind` distinguishes paper_result, prior_work, schematic, theory or limitation. `conditions`, `unit`, `population`, `metric`, `uncertainty` can carry scientific context. These are Agent-written facts, not inferred by the builder.
- Source quotes validate location only. A number occurring on a page does not prove a comparison or conclusion. Inspect the full figure/table and nearby text.

## Slides and edits

`slides` is the entire final presentation order. `source_slide:N` clones that original slide, including its relationships and inherited design. `replace:[{id,text}]` replaces an editable text shape, preserving its first paragraph/run styling. Use short plain text when a mixed-format mathematical expression would be damaged; preserve or edit rich OOXML separately if required. The operation does not preserve the original word-by-word emphasis of replaced text. Unchanged shapes remain untouched.

`remove:[id]` deletes explicitly chosen top-level content shapes, not a whole layout. It fails for nonexistent or nested targets. Do not remove branding or protected items. Grouped content needs targeted editing in a suitable tool.

`keep:true` with `source_slide:N` keeps the original slide bytes and original notes. It does not apply any new edits or notes. An edit plan must include the retained slides in order, with source evidence in the external map. Use mode `edit` to retain original notes as provenance on modified slides. Clearly identify outdated source notes in the change record if they conflict with corrected content; current claim/sources lead the new notes.

Instead of `source_slide`, use `layout:"ppt/slideLayouts/slideLayoutN.xml"` **as reported by inspect**. The builder creates a slide using that layout's placeholders. It preserves the real master and theme and copies placeholder positions. Do not assume layout IDs or title/body shape IDs. Inspect again if unsure.

## Editable content

All `box` values are **inches**, [x,y,width,height], measured against the template. Text sizes are PowerPoint **points**. The builder does not auto-shrink text. Keep source figures at their original aspect ratio.

Text:

```json
{"type":"text","name":"Body","text":["A concise point","Another necessary point"],"box":[0.6,1.6,5,2],"size":22,"bullets":true}
```

Optional font/color/bold/fill override the plan style. Use an added object only in inspected free space. Added objects have editable text, not rasterized lettering.

Simple native diagram nodes and pointing arrows:

```json
{"type":"shape","shape":"rect","name":"Source-grounded node","text":"ACTUAL OPERATION","box":[1,2,2.5,0.65],"size":20,"fill":"EEF4F8","line_color":"172B4D","evidence":"E3"}
{"type":"arrow","name":"Verified relation","start":[2.25,2.65],"end":[2.25,3.2],"line_width":2,"color":"172B4D","evidence":"E3"}
```

`shape` supports `rect`, `roundRect`, `ellipse`; its text is centered and editable. `arrow` is a native straight connector, with the arrowhead at `end`; `arrowhead:false` makes a line segment for a branch. Coordinates are slide inches, not source-image pixels. Connectors are placed geometrically, not attached to nodes: after moving a node, update incident endpoints. Use several segments for an inspected branch. Every node/arrow must cite evidence on the slide. Trace input/output, branch, merge and operation order against the source; arrow geometry alone cannot validate a mechanism. Keep a source locator and mark redrawn schematics. For plot callouts, place tips beside the actual curve/point and never cover data, axes or uncertainty. Text labels remain separate native text objects. Do not infer missing numeric coordinates or turn a source schematic into a measured result.

Original source image:

```json
{"type":"image","name":"Figure 3b","path":"/app/work/figure3b.png","evidence":"E3","alt":"Describe what the source panel shows","box":[0.6,1.5,7,4.4]}
```

The image must cite an evidence ID on that slide. It is fitted with no stretching or hidden cropping. Keep its source sidecar. Text, axes and legend inside a crop are still pixels, not editable individual labels; do not claim otherwise.

Native PowerPoint table:

```json
{"type":"table","name":"Table 2","evidence":"E2","box":[0.6,2,6.4,2],"widths":[3.6,2.8],"size":19,"rows":[["Configuration","Latency (ms)"],["A","18.4"],["B","15.1"]]}
```

Values above are synthetic syntax examples. Use the actual source, preserve all required rows/columns and distinguish absent values from zero. Header and cells are native editable table objects. `widths` must sum to box width. Tables do not invent totals or calculate statistics.

Native chart with editable embedded workbook:

```json
{"type":"chart","chart_type":"column","name":"Mean latency","evidence":"E2","source_note":"Actual source file, page and table row","box":[0.6,1.6,10,4.8],"unit":"ms","categories":["A","B"],"series":[{"name":"Mean latency","values":[18.4,15.1]}],"size":18,"data_labels":true}
```

`chart_type` is `column` or `line`. Values are literal numbers from exact source data, not estimates from a picture. Category and series lengths must match. Categorical line charts space categories equally, so use another tool for numeric/irregular x axes. The chart has native axes/series, cached data and a small XLSX with source notes. Verify both the rendered chart and the embedded worksheet. This creates new literal-data workbooks; it must not replace an existing formula workbook that the task requires preserving. Do not omit error bars or a log scale by silently selecting a simpler chart. Use a source crop or another appropriate authoring tool when required details exceed this helper.

`axis_number_format` optionally sets the native axis format; the default is `General`, checked in both LibreOffice and PowerPoint. Avoid an optional-decimal pattern that leaves a trailing decimal point in the actual renderer. Data labels retain the literal source values. The unit suffix is added once to series labels and workbook headers.

For every displayed quantitative claim, include `facts` on its slide:

```json
{"display":"18.4","evidence":"E2"}
```

If legitimately changing representation, add `source_value` and `transform` with the explicit calculation and units. The script checks source presence and displayed value presence; the Agent must verify the transformation mathematically. Include facts for titles, callouts and tables, not just body bullets.

## Saved outputs

- `presentation.pptx` (or deck_name): actual editable deck.
- `evidence-map.json`: input hashes, source locators, per-slide claims, facts and uncertainty.
- `speaker-notes.md` plus native notes: presenter cues and sources.
- `build-plan.json`, `build-record.json`, `changes.json`: reproduction inputs, environment and edits.
- `render/`: actual Office-exported PDF, every PNG and render.json bound to the deck hash.
- `audit.json`: mechanical checks. `review.json`: Agent's actual visual/scientific review, authored after inspection.
- `result.json`: Agent writes this using the **original case contract**, not a static helper schema.

The renderer returns nonzero for failed rendering. The audit returns nonzero for mechanical errors. Warnings require review. Some template features, inherited typography and grouped objects need visual/Office checks beyond the helper. Do not suppress a warning without documenting why it is benign or how it was fixed.
