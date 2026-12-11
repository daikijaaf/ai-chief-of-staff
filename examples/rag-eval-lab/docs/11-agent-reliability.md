# Agent Reliability: Retries, Stopping, and Budgets

## Retry Limits
Reliability starts with limits. When an action fails, an agent may retry the failed step a small number of times, then fall back to a reduced plan, and finally report what could not be completed. Unlimited retries burn tokens and time without improving the outcome.

## Stopping Conditions
Every agent run needs explicit stopping conditions: the goal is met, a maximum step count is reached, the same failure repeats, or a token budget is exhausted. Stopping is a success of the control design, not a failure of the agent, because a run that stops with a clear reason can be inspected and resumed.

## Safety Gates
Some actions must never be completed autonomously. Purchases, payments, sending messages, and submitting reservations should stop at a human confirmation gate. Restricting an agent to an allowlist of domains is a second layer of protection, keeping it away from sites outside the task.
