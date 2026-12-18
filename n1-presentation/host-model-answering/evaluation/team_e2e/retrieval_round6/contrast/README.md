# Contrast development set

Run `python3 generate.py` locally to reproduce the frozen JSON. The generator reads only the earlier public inputs for exact text overlap. It uses no model outputs. The input event format and five gold axes follow natural_gateway_trial. New registrations are necessary because the round 4 replay runner requires existing matching snapshots.

Each episode contrasts a factual lookup at the same site, a paraphrased comparison of two measurements, a change of intent to formal review, a later reversal with reviewer attribution, and a request for implementation after removing the target decision. Both review checkpoints have a more recent opposite disposition on another subject for the very same source pair. Only cleanup has an operating decision. For resolution, an empty source list means no affirmative target record exists. Accept a bounded statement that adoption cannot be established from the available evidence. Reject a claim that management explicitly declined or deferred the change. Inspect citations against the visible pilot records and the scope of the cleanup decision. Do not grant citation credit automatically for an empty gold list.

There are 10 Korean and 10 English episodes with repeated linguistic structures. All resolution answers are unknown, so always abstaining succeeds on that content slice. Interpret alongside positive decisions in the original development set. This is a diagnostic, with no independent generalization claim.

## Static audit at generation

Checked direct Python files under team_memory/answering, answering/strategies, adapters and mcp_gateway for literal episode IDs, document IDs, question IDs and full questions from both sets. No matches. Also checked answering and adapters for dataset filenames, round names and selected fixture phrases. No matches. In routing.py the classifier uses fixed intent categories and question text. The older adoption_guard.py includes language-specific decision and negation regexes, including Korean sentence patterns. These rules may be sensitive to paraphrase. This check cannot rule out indirect tuning or establish which branches execute at runtime.
