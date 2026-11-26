# M2: multi-query (RAG-Fusion) rewrites
TASK: for each item write THREE search queries from different angles, all in the policy's own vocabulary (8 to 25 words each, no question words, no policy name):
 1. angle "benefit_or_limit": the benefit, cover or limit (amount, cap, sub-limit) the situation touches
 2. angle "exclusion_or_condition": the exclusion, condition or eligibility rule that may apply
 3. angle "definition_or_waiting": the definition of the key term, or the waiting period / time rule
Do not answer the question.
OUTPUT: JSON list: [{"id": "...", "benefit_or_limit": "...", "exclusion_or_condition": "...", "definition_or_waiting": "..."}]
