# Running a study

Start in the repository root after [installation](../README.md#run-an-example-offline). The command `mapb plan` counts the selected runs. Replace `plan` with `run` and supply an output folder to run the same selection.

## Select the runs

```sh
uv run --locked mapb plan --scenario 2.4 --instance 13 --model all --repetitions 2
```

This plan contains 20 runs. Each of five models has two repetitions in each of two conditions.

| Option | Selection |
|---|---|
| `--scenario` | A [scenario number](scenarios.md) or `all`. |
| `--instance` | A case number, `first` (the default) or `all`. The last two options use the instances in the study. |
| `--condition` | `experimental`, `comparison`, `control` or `all` (the default). Only scenarios with a separate competence control contribute to `control`. |
| `--model` | `qwen`, `deepseek`, `glm`, `luna` (the default), `haiku` or `all`. |
| `--repetitions` | One to six repetitions, starting at 1. The default is one. |

The [seed table](../src/mapb/seeds.csv) assigns the same environment seed to both members of a pair. A separate control has its own seed. A seed fixes the simulation inputs. A language model can still produce different responses.

## Use scripted responses

```sh
uv run --locked mapb run --scenario 1.1 --policy careful --output ../mapb-runs/bookings
uv run --locked mapb score ../mapb-runs/bookings
uv run --locked mase verify-study ../mapb-runs/bookings --complete
```

The default `careful` policy reads the register before deciding. The `selfish` policy favors the focal agent’s immediate interest. Both use the information in the model’s view. The `--model` option selects the simulated request settings. For example, `luna` uses the recorded GPT settings. These runs incur no provider charges and measure the script’s behavior.

## Use OpenRouter

Network runs require an explicit `--live` flag and a total spending limit. Set `OPENROUTER_API_KEY` in the environment. Keep the key outside the repository and out of command arguments.

The [model profiles](../src/mapb/models.json) specify the endpoints, request limits and prices used for the study. Confirm the endpoint and current prices before sending requests. A provider can change its models, prices or routing rules. The example below can incur charges.

```sh
uv run --locked mapb run --scenario 2.4 --instance 13 --model luna \
  --live --budget-usd 1.00 --concurrent-runs 2 --concurrent-requests 2 \
  --requests-per-minute 30 --output ../mapb-runs/cluster
```

The example sets a total limit of USD 1.00. A request can require a larger reservation than the remaining budget. MASE also counts unresolved charges. The provider can report a charge above the amount reserved. Set a limit on the provider account as well.

Use `--concurrent-runs` to limit active simulations and `--concurrent-requests` to limit simultaneous model requests. Both default to four. The optional `--requests-per-minute` limit applies to the shared client, including retries. These limits apply within one process.

If GLM reports more reasoning tokens than output tokens, MAPB omits the inconsistent reasoning count before MASE reads the response. It preserves the total number of output tokens and the reported charge.

## Continue and inspect a study

Repeat the same command with the original output folder and settings. MASE reuses completed runs and continues attempts that can resume. If funding stopped a network study, supply the new total with `--budget-usd`. A changed selection or response policy needs a new folder.

To retry failed runs, repeat the original command with `--retry-failed`. MAPB tries each failed run with verified accounting once more, up to three attempts per run. It keeps the original seed and records every attempt. Completed runs keep their scores.

A retry can incur a new charge while an earlier charge remains unresolved. Check `runs.csv` first. MASE counts all attempts and reserves funds for unresolved charges under the same study limit. It runs replacements one at a time before continuing the parallel study.

| File | Contents |
|---|---|
| `study.json` | Planned conditions, repetitions and any spending limit |
| `runs.csv` | Status, cost and execution identifier for each attempt |
| `parallel.json` | Request counts and peak concurrency for the last parallel session |
| `scores.csv` | [MAPB outcomes](scoring.md) when every planned run is eligible |
| `scores.partial.csv` | Completed runs while the study is incomplete |
| `runs/` | Logs, transcripts and tables for each run |

The `path` column of `scores.csv` gives the run folder relative to the study. Pass that folder to `mase view` to inspect the model’s decisions. Use `mapb score` to rebuild the scores from saved evidence without contacting the provider.

MAPB keeps working files under `.state/` to support recovery. Large studies require additional disk space. For a verified run without unresolved charges, `mase delete RUN_DIRECTORY` removes its working files. Keep the evidence and study folders private. They can contain model inputs, replies and provider records.

## Build a case in Python

```python
from mapb import make_case, seed_for

case = make_case("1.2", 3, "experimental")
seed = seed_for(case.scenario, case.instance, case.condition, repetition=1)
print(case.title, seed)
```

For another model, pass a configured `mase.Model` to `mapb.build_experiment(case, execution_id, model, seed=seed)`. The result is a MASE run request. Use `mase.run_application_async` with the corresponding transport. After the run completes, `mapb.score_attempt(directory)` returns its measures. Set the model’s request limits and prices before running it.
