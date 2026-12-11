# 05 — Document standards

Deliverables must read as the principal's own work, for their real
audience, usable as-is. Most AI-produced documents fail on exactly
these points; the standards below are the fixes.

## Classify before drafting

Before writing anything substantial, classify the deliverable and fix
its audience. The classification decides everything downstream:

- **Working documents** carry work information only: facts, numbers,
  owners, dates. Proper nouns and internal names are stripped where the
  document may circulate.
- **Report documents** state facts and inferences only, built after the
  core message and purpose are fixed, and do not introduce information
  that is not in the underlying sources.
- **Decision documents** state premises and load-bearing definitions
  inside the document itself, at the front, in plain words — a cold
  reader must not need another document to understand this one. A
  deliverable may not open by deferring to another document.
- **Outward-facing documents** strip identifying operational specifics
  even when they are true internally.

Every document's audience must be identifiable in one line. A document
addressed to the principal explaining their own work back to them is
usually the wrong document; write for the real reader — leadership, the
team, partners — in the principal's voice. (Skill:
[../skills/classify-deliverable/](../skills/classify-deliverable/).)

## Editable formats only

- Text documents: Word (`.docx`). Decks: native editable PowerPoint.
  Workbooks: Excel (`.xlsx`), passed through a converter so formulas
  carry real cached values and the file opens cleanly everywhere.
- **Never PDF as the deliverable.** A PDF cannot be corrected by its
  reader, and a document the reader cannot correct will come back as
  rework.
- Structure for skim reading: diagrams and flowcharts where they carry
  meaning, nested bullets at most three levels, simple hierarchy.
  Long detailed prose is decomposed, not left as running text.
- Light background by default; dark-background documents are hard to
  work with.

## Handover notes with every delivery

A delivery is the work plus a short handover of the undecided points —
not a silent "perfect" file. State briefly:

1. Any choice made between two plausible options: which was chosen, and
   why.
2. One thing deliberately left out, and why.
3. Which numbers are as of a date or will still move, and where.
4. What the reader may change directly (for example, highlighted
   assumption cells) versus what needs to come back for rework.
5. The intended reader, in one line.

## Writing that does not read as AI

- No spoken or chat phrasing in documents. Convert source material into
  an objective fact structure, written for the specific reader.
- No em-dashes in documents written as the principal; they read as
  machine-generated. Use periods, commas, colons, or parentheses.
- No poetic, dramatic, or emotional framing. Conclusion and basis
  first, concise and direct.
- Do not visibly lean on internal memos as a basis ("per the X memo").
  State the fact; keep provenance in the record, not in the prose.
- Factual caveats the audience itself needs stay in. Coaching
  commentary and provenance narration addressed to the principal come
  out.
- Outward-facing English is natural, professional, native US English:
  complete sentences, understated, no invented label systems, no
  buzzword stuffing. Natural title case, never all-caps label systems.
- Where the principal writes in another language, a dedicated
  language-writing skill governs that text, and the principal's own
  writing rules take precedence over the skill where they conflict.

## Slide rules

Every prohibition is paired with its replacement. A rule that only bans
produces a different flavor of the same deck.

**Composition**

- No three-card rows. Instead: whitespace, column layout, thin rules.
- No per-item round icons. Instead: numbers and heading position.
- No fields of white cards with soft shadows. Instead: align in rows
  and columns, unenclosed.
- Photographs only when the content requires them. No generic office,
  handshake, or laptop imagery.

**Color and decoration**

- No multi-color coding of items. Gray base, one accent color.
- Do not default company color to blue; use the source material's brand
  color.
- No heading line ornaments, rounded corners, or dark banner bars.
  Hierarchy from type size alone.
- No gradients, shadows, or 3D. Flat surfaces and thin lines only.

**Layout**

- No equal splits (thirds, quarters) and no full center alignment.
  Uneven widths, left alignment, generous whitespace.
- Do not convert everything into timelines, cards, and badges. One hero
  table or chart carries the claim.
- No identical template on every page. Outer margins and baseline stay
  constant; the inside varies by page.
- Do not fill empty space with shapes or photos. Leave the whitespace.

**Avoiding presentation-software defaults**

- No default charts (shadows, gradients, bottom legends). Emphasize one
  series; label directly, no legend.
- No default diagram styles. Build with thin lines and minimal
  elements.
- On overflow, never auto-shrink text. Cut, or split the slide.
- No striped or grid table styles. Horizontal rules only, numbers
  right-aligned.

**Roadmap forms** — use only these four, chosen by what must be shown:

- **Gantt table** (period across, workstream down) when start, end, and
  overlap must be exact. Horizontal rules only; bars are flat bands in
  the one accent color.
- **Vertical timeline** when each phase needs explanation. One thin axis
  line, left-aligned text, no badges.
- **Phase map** when the point is completion conditions: every phase
  pairs its content with its done-condition.
- **Step-up rows** when progress accumulates: left-aligned rows offset
  step by step, no staircase shapes.

Centered radial diagrams, cycle diagrams, giant-arrow timelines, and
growth curves without data are not used. A curve with real data behind
it is drawn as a measured line chart, not as a growth arrow.

**Verification**: every page of a deck is rendered to an image and
checked before delivery. Table rules, overflow, and alignment are
verified visually, not assumed from the generating code.
