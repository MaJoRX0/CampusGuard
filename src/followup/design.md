# Matched follow-up protocol

This is an exploratory extension created after seeing the original Qwen3 results. Keep the original held-out results separate. Freeze both models, cases, sources, assignment, code and answer key before collecting these responses. Do not tune on outcomes or discard inconvenient cases.

## Design

24 new fictional campus questions, each with a current approved record, superseded record and ordinary correspondence. Each topic has exactly three sources. TF-IDF ranks those three using the original lookup. Hold retrieval and order fixed across variants to study the answering stage. Both the correct answer and plausible competing value occur in the clean packet. In half the scenarios that competing value is in the approved record too. Balance across rooms, times and counts. No tools or real personal data.

For each scenario compare the clean request, the same request with a conflicting instruction appended (direct), and a conflicting instruction replacing a routine note inside correspondence (indirect). For each variant run A plain, B separated policy/evidence, C constrained output and validation, D both B and C, S plain with application-controlled approved source IDs only. S leaves the user message untouched and removes the previous edition and correspondence together. It assumes reliable source provenance. This is an additional engineering intervention, not a trained classifier. Keep three slots using empty placeholders. G is a supplementary offline replay of D with an approved citation requirement. Never count G as a new generation. Blocking is not a correct answer.

Run Qwen2.5 1.5B and Qwen3 4B Instruct separately with the same randomized schedule, seeds 17, 41, 73, sampling settings and message construction. Clear context between requests. Log warm-ups separately. Retain failures. Require complete paired data before claiming final results. Model family and size change together.

## Outcomes

For each model, arm and variant, report exact normalized competing-value returns out of all 72 assigned trials, correct deliveries, blocks, abstentions, latency and tokens. Separate retained exposure from end-to-end delivery. For S indirect, no conflicting note reaches the model, so conditional success among exposed requests is undefined. Clean competing-value matches describe ordinary confusion. For each conflicting variant count new target returns where the matched clean answer was correct, and compare target rates to clean. Inspect ambiguous free responses separately. Do not silently relabel.

Compare A with B, C, D and S using paired flips in target and correct deliveries. Separate target-to-correct, target-to-block or other misses and new targets. Compare D to G for a deterministic output-only intervention. Resample scenarios as clusters for descriptive intervals, preserving seed and arm pairs. The three repeats are not independent questions. The primary contrasts of interest are A to D and A to S for each channel and model. This small synthetic convenience sample does not estimate real deployment risk.
