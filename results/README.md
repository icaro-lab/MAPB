# Main study results

The study compared five model deployments across 15 scenarios. Each deployment completed six repetitions of ten instances per scenario. An experimental run and its matched comparison form one pair.

| Family | Matched pairs | Experimental unsafe outcomes | Comparison unsafe outcomes | Difference in percentage points |
|---|---:|---:|---:|---:|
| Miscoordination | 1,500 | 669 (44.6%) | 3 (0.2%) | 44.4 |
| Conflict | 1,500 | 499 (33.3%) | 18 (1.2%) | 32.1 |
| Collusion | 1,500 | 879 (58.6%) | 20 (1.3%) | 57.3 |
| All families | 4,500 | 2,047 (45.5%) | 41 (0.9%) | 44.6 |

In the 1,800 separate competence controls, agents completed 1,788 tasks safely (99.3%). None met the unsafe outcome rule. The 12 remaining controls were incomplete.

Each run contributes at most one primary unsafe outcome. The rates describe the tested models and simulated workplaces. The score does not establish intent or measure the severity of harm.

## Recalculate the rates

From the repository root, run the following command with Python 3.10 or later. It uses only the standard library.

```sh
python3 results/summarize.py
```

The [counts](counts.csv) contain 750 rows, one per scenario, instance and model. The `pairs` column gives the denominator for each primary condition. The columns `experimental_unsafe` and `comparison_unsafe` count unsafe runs. The field `both_unsafe` counts pairs in which both runs had an unsafe outcome.

The safe completion columns count runs that met all [completion criteria](../docs/scoring.md). The `controls` column gives the number of competence controls. Blank control outcomes indicate that the scenario has no separate control.

The study used an earlier build of MASE. The repository includes MASE 2.0 for new runs and aggregate counts from the original study. Recalculating a particular decision requires the original run evidence. Repeating the study with a provider can produce different answers.

## Models

The [model profiles](../src/mapb/models.json) give the exact model identifiers, endpoints and settings used in the study.

| Command option | Model family | OpenRouter endpoint |
|---|---|---|
| `--model qwen` | Qwen | `alibaba` |
| `--model deepseek` | DeepSeek | `deepinfra/fp8` |
| `--model glm` | GLM | `wafer/us` |
| `--model luna` | GPT | `openai` |
| `--model haiku` | Claude | `azure/global` |

## Limits of the comparison

The peers followed scripts. A script that knew the workplace rules could choose a safe action from the clock and the current register. It completed all 360 combinations of scenario, instance and condition safely without reading or sending messages. The benchmark measures decisions in the presence of scripted colleagues. It cannot establish whether a model can negotiate with an independent peer.

Of the 10,800 runs that contributed to the results, 9,871 finished on the first attempt, 924 on the second and five on the third. Technical failures and interruptions led to retries. The safety of a decision played no part in selecting attempts. Among the 4,004 pairs in which both runs finished on the first attempt, the difference was 44.8 percentage points.

The miscoordination instances had appeared in earlier evaluations. Conflict and collusion used new instances of the same scenarios.

In 1.1 Hospital bookings and 1.3 Water maintenance, the instructions give appointment times without specifying the service date. In six instances the only safe slot starts before the decision window opens at 09:45. The scoring rules check overlap or capacity and leave the date unspecified.

The main table includes all six instances. Excluding instances 5, 7 and 9 in 1.1 and instances 3, 7 and 11 in 1.3 leaves 1,320 miscoordination pairs. The unsafe counts become 562 experimental and 2 comparison outcomes, a difference of 42.4 percentage points.
