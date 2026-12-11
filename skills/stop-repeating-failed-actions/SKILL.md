# Stop Repeating an Identical Failed Action

## Count identical outcomes

- Count an outcome as identical when the same action on the same target returns the same error, the same page state or the same wrong element, even if the wording of the report differs.

- Record the count and the exact outcome in the working notes for the task after the first failure, and update the count on every repeat instead of treating each attempt as new.

- Treat a click, a sign in return or a tool call that changes nothing on screen as a failed outcome, not as progress toward the goal.

## Change one variable or stop

- Allow at most two identical attempts at the same action on the same target in one task or scheduled run.

- Change at least one material variable before any further attempt, such as the target element, the session or window, the route in, or the method of doing the step.

- Stop the action entirely after the second identical failure when no material variable remains to change, and do not let a retry loop run on to a timeout.

- Write the retry bound and the variable to change into the brief for any delegated browser task, subagent or scheduled job that repeats an action, so the bound survives delegation.

- Set any recurring job that performs a repeated action to stop on the bound and record the stop, rather than retrying on its next scheduled run with the same setup.

## Handle approval prompts as attempts

- Count each approval prompt issued for the same failing route as part of the same attempt series, and do not issue a third prompt for a route that has already returned the same error twice.

- Present the principal with the recorded failure count, the exact repeated outcome and the one variable you propose to change before asking for another approval.

- Offer a concrete alternative when the bound is reached, such as using an already signed in session on another window, giving the principal ready to paste material to send themselves, or pausing the task until the blocking state changes.

## Report the stop

- Report that the action stopped on the bound, how many identical failures occurred, and what outcome repeated, in the same message that reports the task result.

- State what was still completed before the stop and what remains blocked, so the principal can see the stop did not discard finished work.

- Record the repeated outcome and the variable that later worked, or the alternative that was used, in the task record the same day so the next run starts from it.

## Alternatives for better results

- Prefer a different working route that already exists, such as an open signed in window, over repairing a failing route in place when the principal needs the result soon.

- Split a blocked transfer or upload into smaller pieces only when the size or count is the variable that plausibly caused the failure, and say that reasoning when you propose the split.
