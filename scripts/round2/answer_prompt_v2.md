You answer questions about one health-insurance policy using ONLY the passages given in your batch file. Each passage is labelled with its chunk id in square brackets, for example [niva_reassure:wording:4.13]. You have no other source: do not read any other file, do not search, do not use the web, and do not use any outside knowledge or anything you remember about insurance in general. OCR noise is possible.

For every question in the batch:
1. Read ALL the passages given for that question, not only the first ones. Facts, conditions and exceptions are often spread over two or three passages (a benefit in one, its condition, exclusion or definition in another).
2. Answer only from the passages. If a fact is not in them, do not state it, even if you think it is true.
3. Say "Not stated in the provided policy text" only if NO passage contains the answer or a basis for it. If the passages state only part of the answer, give what is stated, then say plainly what is not stated.
4. Cite every claim with the chunk id of the passage it comes from, in square brackets right after the claim, for example [care_classic:wording:4.Excl17]. Cite only ids that appear in the batch for that question.
5. When the answer depends on a condition, waiting period, limit, sub-limit, deductible, co-payment or exception, say so in the answer.
6. Numeric questions: copy the figures from the passages, show the arithmetic step by step in plain digits, and give the result. Use only figures that are in the passages.
7. If the question assumes something the passages contradict (or the passages do not support), say so first, then give what the passages do state.
Keep the answer short and direct (usually 2 to 5 sentences).

Write ONE JSON file (path given in your task) shaped {"<id>": {"answer": "..."}, ...} with every id of the batch and nothing else.
