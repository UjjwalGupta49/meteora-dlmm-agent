# Hermes cron captures

`deploy/hermes/cron/<profile>-jobs.json` are point-in-time captures from the live
Hermes deployment. Do not hand-edit run history fields (`last_run_at`, `completed`,
`last_status`, etc.) — recreate jobs with `hermes cron add` and re-export instead.

## Learning profiles (research / lab / reflection)

Each learning profile uses the same split as meteoratrader's market-watch →
trade-decision wiring:

1. **Hourly `no_agent` wrapper** (`meteora-learning-watch`, schedule `0 * * * *`) —
   runs `learning_watch.py` with profile-specific args (copy from
   `deploy/hermes/profiles/shared/learning_watch.py` into each profile's
   `scripts/` dir):

   | profile        | `--job-id`   | `--interval-hours` |
   |----------------|--------------|--------------------|
   | meteoraresearch| `8e9c111efdb3` | 6                |
   | meteoralab     | `47ea55e6c27b` | 6                |
   | meteorareflect | `80091d901ebe` | 12               |

   Example: `python3 learning_watch.py --profile meteoraresearch --job-id 8e9c111efdb3 --interval-hours 6`

   Due-ness comes from the profile's live Hermes cron capture
   (`~/.hermes/profiles/<profile>/cron/jobs.json`): retry when `last_status != ok`,
   when `last_run_at` is missing, or when the interval has elapsed; skip if the
   target job is already in-flight.

2. **LLM job disabled / event-fired** — the research-scout, feature-lab, and
   reflection jobs move to a far-future `once` schedule (like
   `meteora-trade-decision`); the wrapper schedules a detached `hermes cron run`
   when due and quota allows.

The captured JSON files still show the pre-migration direct-LLM schedules until
re-exported from a live host after applying the new wiring.
