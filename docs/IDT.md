# Intelligence Dependency Threshold (IDT) — proposed framework

Proposed Framework by Mariusz Swita. Introduced in
[*Who Decides What AI Learns?*](https://medium.com/@switamariusz/who-decides-what-ai-learns-0b20b0cfe9dd).
This is a **proposed research construct**, not an established or validated theory.

## Working definition

The point at which an individual or organisation becomes unable to independently evaluate
critical AI-generated conclusions within the time, resources and expertise available.

## Factors named in the proposal

AI capability; complexity of AI-generated conclusions; human verification capacity;
available verification time; independent access to evidence; organisational dependency on
AI; ability to intervene or reverse decisions.

## Toward measurement (open, untested)

A threshold implies a function crossing a boundary. One candidate operationalisation, for a
fixed task family, is:

- outcome: probability that a verifier (human, team, or human + tools) correctly detects an
  incorrect AI conclusion;
- manipulated variables: task complexity, time budget, evidence access, AI assistance level;
- threshold: the region of (complexity, time, evidence) where unaided or minimally aided
  detection falls below a pre-registered acceptable level, or below chance-adjusted baseline.

Problems that must be solved before this means anything:

1. The threshold is task-, person- and organisation-specific; there is no single number.
2. "Independently evaluate" needs a definition: without any AI? With tools but not the
   system under review?
3. Detection rates depend on base rates of errors and on incentives, which must be fixed by
   design.
4. A threshold may not be sharp; a smooth decline may fit better, in which case "threshold"
   is a policy line, not a property of the world.

## What Phase 1 contributes

Nothing directly. Phase 1 has no human participants and **does not establish any human
IDT**. It provides the task generator, error injection and scoring that a Phase 3 human
study could reuse, with complexity and evidence access as controllable variables.

## Related concepts

Automation bias and complacency (Parasuraman & Manzey 2010), appropriate reliance on
automation (Lee & See 2004), cognitive offloading (Risko & Gilbert 2016), and scalable
oversight with non-expert humans (Bowman et al. 2022). IDT differs mainly in framing
dependency as a capacity limit of the evaluator and organisation. Whether it adds
explanatory power beyond these is an open question. References: [literature.md](literature.md).
