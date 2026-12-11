# Multi Agent Systems

## Roles and Decomposition
A multi agent system splits one job between several specialized agents. A planner decomposes a task into subtasks, worker agents carry them out in parallel, and a judge agent reviews the outputs against a rubric. Giving each agent a specific job, rather than every tool and a vague instruction, makes behavior easier to predict and debug.

## State Management
Agents that run for many steps need explicit state management: what has been done, what each worker produced, and what remains. Frameworks such as LangGraph model the work as a graph of nodes with a shared state object, and checkpoints let a long run resume after a failure instead of starting over.

## Comparing Against a Single Agent
A multi agent design is not automatically better. The honest comparison runs the same tasks with one agent and with several, at a similar total token budget, and compares success rate and quality. Coordination overhead is real, and for simple tasks a single agent often wins.
