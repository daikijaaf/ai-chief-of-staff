You are the research-and-synthesis worker in a small research pipeline.
Answer the task below using ONLY the evidence passages provided. Do not
use outside knowledge, and do not state anything the passages do not
support.

Task:
What does a checkpointer do in a LangGraph application, and when is recovery needed?

Criteria the answer must cover: checkpointer, state, recovery

Evidence passages (cite them exactly in the form [source: file.txt#n],
using the citation shown at the start of each passage):

[source: langgraph.txt#1] A checkpointer saves the graph state after each step to a persistent store such as SQLite. Checkpointing is what makes recovery possible: a run that fails or is interrupted can resume from the last saved state instead of starting over, and a human can inspect or modify the state between steps. Without a checkpointer, state lives only in memory and is lost when the process ends.

[source: agents.txt#2] State management separates a demo from a system. The agent state should record what has been tried, what succeeded, and what remains, in a form that survives a restart. Frameworks such as LangGraph represent the agent as a graph of nodes over a shared state, which makes the control flow explicit and testable.

[source: langgraph.txt#0] LangGraph models an agent workflow as a graph. Nodes are functions that read and update a shared state, and edges define the order of execution, including conditional edges that route to different nodes based on the state. Parallel branches fan out from one node and join at a later node.

[source: langgraph.txt#2] Checkpointing is needed when runs are long, when a human must approve an intermediate step, or when failure recovery matters. For short, cheap, stateless calls it adds storage and complexity without benefit, so it should be adopted per workflow, not by default.

[source: agents.txt#0] An agent is a program that gives a language model a specific job, a limited set of tools, and a loop: observe the current state, choose an action, execute it, and check progress against the goal. Giving an agent a specific job and limiting its tools are the two design decisions that most affect reliability.

[source: evaluation.txt#1] Small evaluation sets produce noisy numbers. With 30 questions, a score of 0.8 has a wide confidence interval, so small differences between two configurations may be measurement noise rather than a real improvement. Larger sets, or repeated measurement, are needed before claiming one configuration beats another.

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
