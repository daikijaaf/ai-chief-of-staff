# Browser Agents

## The Observe Plan Act Loop
A browser agent operates a web browser to complete a goal, such as finding a piece of information on a site. It works in a loop: observe the current page, decide the next action, act by clicking or typing, and then check whether the goal is closer. The observation can come from the page structure, called the DOM, from a screenshot, or from both.

## Tools and Page Navigation
The agent's tools are browser actions: open a page, follow a link, fill a form field, scroll, and read text. Web navigation fails often in practice, because pages change layout, load slowly, or block automated access. An agent design must expect failed actions as a normal case, not an exception.

## Demonstration Tasks
A useful demonstration task has a checkable outcome, for example opening the first unit of a free online course, or confirming the opening hours and closing days of a shop on its official site. Vague tasks cannot be scored, so demonstrations should be chosen for verifiability.
