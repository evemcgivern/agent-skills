# Architecture diagram

One diagram per design. It helps the people who build the design. It is not decoration.

## Content rules

- Draw each component once. Merge two components that always travel together.
- Mark each component as new, changed or existing, using the checked facts in `facts.md`. Never draw a table, route or service you did not check.
- Name the issue or document that builds each component.
- Draw only connections that carry information. Label each with what moves (a request, a charge, a save), in a few words.
- Mark any choice the human has not made as a dashed box. When the human decides, redraw it solid.
- Keep it to 9 components or fewer. If the design needs more, draw an overview and one detail diagram.
- Show trust boundaries (browser, server, database) as labelled zones.

## Tool choice

1. If the diagram-design skill is available, use it and run its own checks.
2. If it is not, write Mermaid (`flowchart LR` or `flowchart TD`). Use `subgraph` for zones and `classDef` for new, changed and existing. Keep node text short.
3. Put the Mermaid source in the issue or document inside a fenced `mermaid` block so it renders and stays editable.

## Checks

- Every component in the diagram appears in `facts.md` or the merged design. Every new component has an owner issue.
- Redraw the diagram when a decision changes the design. A stale diagram is worse than none.
- If you could not look at the rendered diagram, write "not visually reviewed" next to it.
