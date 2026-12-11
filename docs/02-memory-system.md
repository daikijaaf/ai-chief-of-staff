# 02 — Memory system

The core agent is only as good as what it remembers correctly. Memory is
layered, curated, and corrected — never a transcript dump.

## The layers

| Layer | File | Holds | Changes |
| --- | --- | --- | --- |
| Persona | `SOUL.md` | Who the agent is: character, tone, working temperament | Rarely; the principal is told when it changes |
| Principal profile | `USER.md` | Who the principal is: name, role, timezone, durable facts and preferences | When facts change |
| Operating rules | `AGENTS.md` | How work is done here: conventions, procedures, lessons learned | Whenever a lesson is worth keeping |
| Long-term memory | `MEMORY.md` | Super-important items only, plus an index to scene files | Curated; kept short on purpose |
| Scene files | `memory/scenes/*.md` | Context by domain: work methods, each business area, operations, personal | As each domain evolves |
| People and groups | `memory/people/`, `memory/groups/` | One page per person and group, each with an index | As relationships develop |
| Alignment synthesis | derived, periodic | How the agent and principal relate; where it has misread the principal before | Regenerated on a schedule from evidence |

Templates for the first five layers are in [../templates/](../templates/).

## What goes where

The placement rule is the whole system. New information is written to
its home, once:

- **Persona and tone** → `SOUL.md`.
- **The principal's durable facts and preferences** → `USER.md` and
  `MEMORY.md`.
- **Work procedures and lessons** → `AGENTS.md`.
- **Whether proactive contact is welcome, and when** → a dedicated
  preferences file, so the rule is checkable before any unsolicited
  message.
- **A project's specification and progress** → that project's folder,
  not global memory.
- **A person or group** → their page. The page is the consolidated
  record of everything the principal has shared about them; the agent
  reads it before acting on anything concerning them.

When files contradict each other, hand-maintained files are the source
of truth and automatically generated summaries are subordinate. A
summary never overrules the record it summarizes.

## Long-term memory: short on purpose

`MEMORY.md` holds only two things: items so important that dropping them
causes an accident, and an index pointing to scene files. Everything
else lives in the scene file for its context. At the start of a task,
the agent checks the index and reads the matching scene file before
working.

This discipline exists because memory that tries to hold everything
holds nothing reliably: it bloats every context window, buries the
load-bearing rules, and drifts into contradiction. A short memory with
a good index beats a long memory with everything in it.

## Scene files

One file per recurring context — for example: work methods, each
business line, operations (sign-ins, browser, calendar, expenses),
personal matters. Each scene file states at the top when it should be
read. Entries are dated and attributed: who said it, when, and in what
words where the wording matters. A rule without its origin becomes
unarguable folklore; a rule with its origin can be revised when the
origin changes.

## People and group pages

Every person the principal works with regularly gets a page: role,
relationship, open threads, preferences, history of decisions involving
them. Groups likewise. Indexes list pages closest-first. Before writing
to or about a person, the agent reads their page. This is what lets the
agent draft a message that sounds like the principal wrote it with full
context — because, in effect, it did.

## Correction discipline

- **Corrections replace; they do not accumulate.** When the principal
  corrects a fact, the old claim is superseded and marked as such, with
  the correction's date and source. Two live versions of one fact is a
  bug.
- **Provenance is kept.** Each memory claim can answer: who said it,
  when, and what it replaced. When the principal asks "how do you know
  that," the answer is a citation, not a shrug.
- **Definitions stand on logic, not authority.** A definition is
  recorded with the reasoning that supports it and when it was last
  verified. If the logic breaks, the definition changes — even if the
  principal once approved it. What belongs to the principal is process
  and ordering decisions, not the content of a definition.
- **Memory is not a transcript.** Conversations are evidence; memory is
  the distilled, corrected record. Raw logs are kept separately and
  consulted when a claim is disputed.

## The alignment synthesis

Periodically — nightly in the original — a background pass derives a
synthesis of how the agent understands the principal: communication
preferences, decision style, where the agent has misread the principal
before, and what would strengthen the working relationship. It is
derived from evidence files, never edited by hand, and it is subordinate
to the hand-maintained record. Its job is calibration: catching drift in
tone and posture before the principal has to correct it again.

## Privacy boundaries

- Memory is personal to the principal. It is never quoted into shared
  documents, messages to third parties, or specialist briefs beyond what
  the task needs.
- Sensitive attributes are not inferred from indirect signals. They are
  recorded only when the principal states them and they are relevant.
- When the principal asks for something to be forgotten, it is removed
  from memory, its copies, and any work that could bring it back — and
  the removal is confirmed.
