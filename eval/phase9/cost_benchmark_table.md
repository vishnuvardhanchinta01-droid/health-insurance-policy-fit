| system | cases | exact | exact rate | error types (wrong answers) |
|---|---|---|---|---|
| A: LLM only | 20 | 8 | 40% | other 11, waiting_period_ignored/insurer_pays_whole_bill 1 |
| C: passages + parameters, no engine | 20 | 18 | 90% | other 2 |
| E: agent + engine | 20 | 20 | 100% | none |
| E, only cases whose inputs the agent's tool can carry (post hoc split) | 16 | 16 | 100% | |
