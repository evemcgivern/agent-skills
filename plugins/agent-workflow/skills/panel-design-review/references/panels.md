# Panels by problem type

The agent lists apply to the full panel. The lean size uses one design agent and one reviewer. The ground checks apply to both sizes. In the lean size, ignore the advice here to merge panels or add reviewers.

A design can be several types. Name every type that applies in `brief.md` and `facts.md`. Then merge the panels: take the union of the agents to include, skip an agent only if every type allows it, and give the most weight to the heaviest stage of any type.

| Problem type | Agents to include | Agents to skip | Most weight on | What the ground step checks |
|---|---|---|---|---|
| 1. User-facing flow or screen | UX designer, accessibility reviewer, content designer | backend architect, cartographer | Attack, on usability and accessibility blockers | Existing screens and the code that renders them |
| 2. Data model or schema | Backend architect, database specialist | content designer, cartographer | Attack early, always | The real schema, row counts and access rules, with read-only queries |
| 3. API or integration | Backend architect, security reviewer | content designer, cartographer | Ground, then attack | Call sites (`file:line`) and the contracts on both sides |
| 4. Content or generation feature with AI output | Domain expert, content agent, prompt or AI engineer | cartographer, unless the content is spatial | Design relay, then attack on output quality | The real prompts, schemas and cost per call |
| 5. Billing, auth, security or multi-system change | Backend architect, security reviewer, plus the domain agents for each system | none | Attack: always run it, plus a reviewer on a different vendor's model where available | Live configuration of every system involved |
| 6. Spatial or visual content | Specialist for the subject (for example a cartographer), accessibility reviewer | backend architect, unless data changes | Design relay, then a visual check | The generator's real limits: sizes, counts, failure cases |

Notes:

- Mark any visual output "not visually reviewed" unless someone looked at it.
- Roles are examples. Use the agents your host has.
