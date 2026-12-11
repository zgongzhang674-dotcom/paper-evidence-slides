# Paper Evidence Slides / 论文转学术 PPT

An Agent Skill for source-grounded academic talks in an actual PowerPoint template. The Agent reads the research, chooses the narrative, fills the template and inspects the actual rendered deck. Small Python helpers handle PPTX package preservation, editable objects, source crops, evidence records and mechanical checks.

适合从原始论文生成学术汇报，以及在给定原稿上有范围地修改。核心交付是可编辑 PPTX、页级证据、讲解备注、真实 PDF/PNG 和版本记录。不会替代科学判断，也不会从论文题名或领域标签生成实验结果。

## Installation and invocation

Install this folder as a skill, keeping `SKILL.md`, `scripts/` and `references/` together. In the challenge the evaluator installs it at `/skills/weekly-skill`. No private file, model account or API key is required.

Ask an Agent: “Use paper-evidence-slides to turn the supplied paper into an academic talk. Read the attached task and case contract, use the actual required template/starting deck, preserve sources and provide editable output with real previews.” Supply the actual paper/material, template, any starting deck, audience, time, slide count, language and output requirements.

Python 3.10+ is required. Prefer preinstalled packages; if missing, use `python -m pip install -r requirements.txt`. lxml edits XML while preserving namespace declarations, Pillow handles image aspect ratios, PyMuPDF handles actual PDFs, and jsonschema validates an actual case schema when supplied. `soffice`/LibreOffice is needed for the default renderer. On Debian/Ubuntu, an administrator can install `libreoffice-impress poppler-utils fonts-dejavu fonts-noto-cjk`. Use the organizer's provided renderer where available. System installation is not performed automatically by the Skill. Run `python scripts/paperdeck.py doctor` to inspect capabilities.

## Reproducible minimal example (synthetic, not official)

From this folder, using Python with the dependencies installed:

```bash
python -B scripts/make_example.py --out /tmp/paperdeck-demo
python -B scripts/paperdeck.py extract /tmp/paperdeck-demo/paper.pdf --out /tmp/paperdeck-demo/extracted
python -B scripts/paperdeck.py inspect /tmp/paperdeck-demo/template.pptx --out /tmp/paperdeck-demo/template.json
python -B scripts/paperdeck.py build /tmp/paperdeck-demo/plan.json --out /tmp/paperdeck-demo/output
python -B scripts/paperdeck.py render /tmp/paperdeck-demo/output/presentation.pptx --out /tmp/paperdeck-demo/output/render
python -B scripts/paperdeck.py audit /tmp/paperdeck-demo/output/presentation.pptx --plan /tmp/paperdeck-demo/plan.json --render /tmp/paperdeck-demo/output/render/render.json --out /tmp/paperdeck-demo/output/audit.json
```

Use a writable local path in place of `/tmp` on Windows and put the Office renderer on PATH. The example generator creates a short synthetic PDF, a real master/layout template and a five-slide illustrative plan. It does not download or impersonate organizer cases. Sample numerical values are invented and explicitly labelled synthetic.

Expected output form (illustrative paths; status is based on the actual run):

```json
{"deck":"/tmp/paperdeck-demo/output/presentation.pptx","slides":5,"status":"built_pending_render_and_review"}
```

The build writes PPTX, native notes, evidence-map.json, speaker-notes.md, build-plan.json, build-record.json and changes.json. Rendering creates an actual PDF and five PNGs. Audit checks mechanical properties. Open the PNGs and the PPTX, inspect the source and record visual/scientific review; the example does not automatically claim success on those dimensions.

For official cases, the Agent reads the supplied source and authors a new plan. It does **not** reuse the example's claims, figures or page count. See [SKILL.md](SKILL.md) for workflow, [plan format](references/plan-format.md) for the complete interface, and [review](references/review.md) for source and rendering checks. `result.json` follows the actual case's output_contract, whose schema is not fixed by this repository.

Use [storyboard guidance](references/storyboard.md) to map the complete source's necessary contributions, evidence and limits into the actual talk constraints. After writing the actual case result, run:

```bash
python scripts/contract.py --case /input/case.json --result /app/output/result.json --output-dir /app/output --out /app/output/contract-check.json
```

Exit 0 means the supported mechanical checks passed, 1 means errors, and 2 means manual contract review remains necessary. Descriptive contracts are checked for field presence, not silently converted into invented schemas. Case IDs, nested JSON Schema requirements and unambiguous artifact paths are checked; scientific meaning and truthful completion still need the Agent's review.

## Method and limits

The main improvement is making the slide plan simultaneously drive an editable deck and a page-level source map. Template slides/layouts are reused rather than restyled from scratch. A short evidence ledger keeps figures, conditions and numbers attached to claims. Native tables, simple charts, basic diagram nodes and straight arrows remain editable; original paper figures remain faithful replaceable images, with this editability limit stated. Source coverage, visual emphasis and accurate protocol boundaries are reviewed against the actual saved pages.

The helper does not support every Office feature. Complex diagrams, equations, scatter plots, error bars, animations, rich-text replacements and grouped objects may need the environment's additional tools. Preserve protected material and verify the final application output. Font substitutions, missing sources, encryption, OCR uncertainty and renderer failures must be disclosed. A successful ZIP/XML check does not prove scientific quality or PowerPoint playback.

The work borrows workflow ideas from [PPTAgent](https://arxiv.org/html/2501.03936v3), [DeepPresenter](https://arxiv.org/html/2602.22839v1), [Paper2Slides](https://github.com/HKUDS/Paper2Slides) and [assertion-evidence research](https://www.writing.engr.psu.edu/research.html). This is an independent implementation, not a reproduction of those systems or their reported results. See [research notes](RESEARCH.md) and [local validation](VALIDATION.md).

Version 1.2.0 retains the actual-render chart-fact fix and unit/grid/axis corrections, and adds exact same-page PDF extraction-order tolerance, original-contract checking, source-to-talk coverage planning and simple editable diagram/callout objects. Two independent local runs used the same original paper and template, followed by comparison with actual author slides and a separately recorded revision. This is a limited one-case evaluation, not an official gain benchmark. The earlier 1.0.0 official score (74.6667) and this version's local validation are recorded separately in VALIDATION.md.

To report an issue, include the command, dependency versions, error and a minimal redistributable input without credentials or confidential research. License: MIT for this Skill's code/docs and synthetic examples; supplied research and templates retain their own terms.
