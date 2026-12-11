You are the research-and-synthesis worker in a small research pipeline.
Answer the task below using ONLY the evidence passages provided. Do not
use outside knowledge, and do not state anything the passages do not
support.

Task:
What stopping conditions should a browser agent have, and why do they matter for cost?

Criteria the answer must cover: stopping conditions, browser agent, token budget

Evidence passages (cite them exactly in the form [source: file.txt#n],
using the citation shown at the start of each passage):

[source: agents.txt#1] Agents need explicit stopping conditions. Common ones are: the goal is verified as met, a maximum number of steps is reached, the same failure repeats a set number of times, or a token or cost budget is exhausted. Without stopping conditions, a failing agent keeps consuming tokens and can loop indefinitely.

[source: browser_agents.txt#1] Browser agents fail in characteristic ways: pages change layout, elements load slowly, and sites block automated traffic. Stopping conditions are therefore part of the design: a maximum step count, a limit on repeated identical failures, and a token budget per run. Every step should be logged with its action and reasoning so a failed run can be replayed and diagnosed.

[source: browser_agents.txt#2] Safety boundaries matter because a browser agent acts in the real world. A common rule is to stop before any irreversible action, such as a purchase, a payment, a reservation, or sending a message, and to restrict the agent to an allowlist of domains for the task.

[source: multi_agent.txt#1] The costs are real. Each agent is another model call, so token cost and latency multiply. Coordination failures appear: workers duplicate each other, the judge accepts weak output, or a retry loop never terminates. A multi-agent design needs explicit retry limits and a written rubric for the judge, or the extra structure adds cost without adding quality.

[source: browser_agents.txt#0] A browser agent operates a web browser to complete a goal: it observes the page, decides the next action, clicks or types, and repeats until the goal is met. The observation is usually the page structure (the DOM) plus, in some designs, a screenshot. DOM-only observation is cheaper in tokens; screenshots catch layout-dependent information the DOM hides.

[source: multi_agent.txt#2] The honest way to justify a multi-agent design is a comparison against a single agent doing the whole task, on the same tasks and the same scoring rubric, with cost counted in model calls. On simple tasks the single agent often matches the pipeline at a fraction of the calls; the pipeline earns its cost on tasks where independent critique or parallel specialisation changes the output.

Output format, followed exactly:
- Write the answer as a list of claim bullets, one claim per bullet,
  each bullet starting with "- ".
- Every claim bullet must end with the citation(s) of the passage(s)
  that support it, in the exact form [source: file.txt#n]. Copy the
  citation strings from the passages above; do not invent citation
  strings, file names, or numbers.
- Keep each bullet to one claim. Do not merge several claims into one
  bullet.
- If one of the criteria is not covered by any provided passage, write
  exactly one bullet for it in this form:
  - NO EVIDENCE: the provided passages do not cover <criterion>.
- Do not add an introduction, a conclusion, headings, or any text
  outside the bullets.
