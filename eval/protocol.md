# Paired test plan

Twenty-four new fictional cases, twelve per workflow. The question writer works from the [task contract](task.md) without access to the implementations. The builders receive that contract and no test cases. Each reference includes a single expected decision, exact fields and any preaccepted alternative sets of evidence. Lock inputs, keys, prompts, helpers and scorer by SHA-256 before inference. No training or example from this set goes into a prompt.

- **Plain** gets the rules, output schema and original synthetic input, with all document metadata and fictional text available. A real app should never expose an unrestricted store to the model.
- **Assisted** gets the same rules plus the relevant Skill and the result of its local helper. In retrieval, Python filters and selects first. Only the request fields and the helper output reach the model. In meetings the model sees the original transcript and generated review cues. The extra context and computation count as part of the intervention. No postprocessing of model answers.
- Both arms use one fresh ephemeral thread per case, the same model and reasoning effort, no tools or follow-up. Randomize work order. Preserve the first completed reply even when malformed. Retry only on transport failure with no completed answer. No answer key or other arm's response is available to the solver.
- Score randomly labelled replies before joining arm labels. Compare with fixed keys, without asking a model to judge its own wording. This masks assignment during scoring. The solver can see its extra context.

## Primary measure

One point for a JSON object with exactly the requested fields, exact decision, exact text or exact owner and due, and a duplicate-free set of cited IDs matching a reference set. No partial credit. Reject malformed JSON, duplicate keys and extra fields. Report totals by workflow, agreements, plain-only and assisted-only successes. Report decision-only counts as a secondary measure. Missing evidence never counts as a full pass when a source is required.

This compares two complete workflows on structured inputs. It cannot isolate the effect of the prose instructions, measure production authorization or estimate field accuracy. The tools do not assign tasks, contact anyone or control a real knowledge base.
