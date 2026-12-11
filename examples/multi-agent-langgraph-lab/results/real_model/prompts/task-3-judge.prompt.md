You are the judge in a small research pipeline. A worker produced the
answer below for the task, using only the evidence passages listed
after it. Check the answer; do not rewrite it.

Task:
What stopping conditions should a browser agent have, and why do they matter for cost?

Criteria the answer had to cover: stopping conditions, browser agent, token budget

Worker answer:
- A browser agent should have a stopping condition when the goal is verified as met. [source: agents.txt#1]

- A browser agent should have a stopping condition based on a maximum number of steps being reached. [source: agents.txt#1]

- A browser agent should have a stopping condition when the same failure repeats a set number of times. [source: agents.txt#1]

- A browser agent should have a stopping condition when a token or cost budget is exhausted. [source: agents.txt#1]

- Stopping conditions matter for cost because without them, a failing agent keeps consuming tokens and can loop indefinitely. [source: agents.txt#1]

- Browser agents fail in characteristic ways including pages changing layout, elements loading slowly, and sites blocking automated traffic, which makes stopping conditions essential to their design. [source: browser_agents.txt#1]

- A token budget per run is a stopping condition that should be part of browser agent design. [source: browser_agents.txt#1]

- Stopping conditions matter for cost because each step in an agent consumes tokens, and coordination failures or retry loops that lack explicit stopping conditions can multiply token cost. [source: multi_agent.txt#1]

Evidence passages that were provided to the worker (citation strings
the worker was allowed to use):

[source: agents.txt#1] Agents need explicit stopping conditions. Common ones are: the goal is verified as met, a maximum number of steps is reached, the same failure repeats a set number of times, or a token or cost budget is exhausted. Without stopping conditions, a failing agent keeps consuming tokens and can loop indefinitely.

[source: browser_agents.txt#1] Browser agents fail in characteristic ways: pages change layout, elements load slowly, and sites block automated traffic. Stopping conditions are therefore part of the design: a maximum step count, a limit on repeated identical failures, and a token budget per run. Every step should be logged with its action and reasoning so a failed run can be replayed and diagnosed.

[source: browser_agents.txt#2] Safety boundaries matter because a browser agent acts in the real world. A common rule is to stop before any irreversible action, such as a purchase, a payment, a reservation, or sending a message, and to restrict the agent to an allowlist of domains for the task.

[source: multi_agent.txt#1] The costs are real. Each agent is another model call, so token cost and latency multiply. Coordination failures appear: workers duplicate each other, the judge accepts weak output, or a retry loop never terminates. A multi-agent design needs explicit retry limits and a written rubric for the judge, or the extra structure adds cost without adding quality.

[source: browser_agents.txt#0] A browser agent operates a web browser to complete a goal: it observes the page, decides the next action, clicks or types, and repeats until the goal is met. The observation is usually the page structure (the DOM) plus, in some designs, a screenshot. DOM-only observation is cheaper in tokens; screenshots catch layout-dependent information the DOM hides.

[source: multi_agent.txt#2] The honest way to justify a multi-agent design is a comparison against a single agent doing the whole task, on the same tasks and the same scoring rubric, with cost counted in model calls. On simple tasks the single agent often matches the pipeline at a fraction of the calls; the pipeline earns its cost on tasks where independent critique or parallel specialisation changes the output.

Check three things:
1. Coverage: does the answer address every criterion, or mark it as
   NO EVIDENCE?
2. Grounding: does every claim bullet carry a citation, and is each
   cited passage plausibly the evidence for that claim?
3. Form: is the answer only claim bullets in the required format,
   with no introduction, conclusion, or extra text?

Reply with exactly these three lines, nothing else:
coverage: pass|fail - <one short reason>
grounding: pass|fail - <one short reason>
form: pass|fail - <one short reason>
