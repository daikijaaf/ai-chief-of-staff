You are the judge in a small research pipeline. A worker produced the
answer below for the task, using only the evidence passages listed
after it. Check the answer; do not rewrite it.

Task:
What does a checkpointer do in a LangGraph application, and when is recovery needed?

Criteria the answer had to cover: checkpointer, state, recovery

Worker answer:
- A checkpointer saves the graph state after each step to a persistent store such as SQLite. [source: langgraph.txt#1]

- Checkpointing makes recovery possible by allowing a run that fails or is interrupted to resume from the last saved state instead of starting over. [source: langgraph.txt#1]

- Checkpointing allows a human to inspect or modify the state between steps. [source: langgraph.txt#1]

- Without a checkpointer, state lives only in memory and is lost when the process ends. [source: langgraph.txt#1]

- Recovery is needed when runs are long. [source: langgraph.txt#2]

- Recovery is needed when a human must approve an intermediate step. [source: langgraph.txt#2]

- Recovery is needed when failure recovery matters. [source: langgraph.txt#2]

Evidence passages that were provided to the worker (citation strings
the worker was allowed to use):

[source: langgraph.txt#1] A checkpointer saves the graph state after each step to a persistent store such as SQLite. Checkpointing is what makes recovery possible: a run that fails or is interrupted can resume from the last saved state instead of starting over, and a human can inspect or modify the state between steps. Without a checkpointer, state lives only in memory and is lost when the process ends.

[source: agents.txt#2] State management separates a demo from a system. The agent state should record what has been tried, what succeeded, and what remains, in a form that survives a restart. Frameworks such as LangGraph represent the agent as a graph of nodes over a shared state, which makes the control flow explicit and testable.

[source: langgraph.txt#0] LangGraph models an agent workflow as a graph. Nodes are functions that read and update a shared state, and edges define the order of execution, including conditional edges that route to different nodes based on the state. Parallel branches fan out from one node and join at a later node.

[source: langgraph.txt#2] Checkpointing is needed when runs are long, when a human must approve an intermediate step, or when failure recovery matters. For short, cheap, stateless calls it adds storage and complexity without benefit, so it should be adopted per workflow, not by default.

[source: agents.txt#0] An agent is a program that gives a language model a specific job, a limited set of tools, and a loop: observe the current state, choose an action, execute it, and check progress against the goal. Giving an agent a specific job and limiting its tools are the two design decisions that most affect reliability.

[source: evaluation.txt#1] Small evaluation sets produce noisy numbers. With 30 questions, a score of 0.8 has a wide confidence interval, so small differences between two configurations may be measurement noise rather than a real improvement. Larger sets, or repeated measurement, are needed before claiming one configuration beats another.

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
