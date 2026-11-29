# Continuous integration

`tests.yml` (already in `.github/workflows/`) runs the secret check and the tests on every push.

`evals.yml` is optional. It runs the evals against Claude with the gate at 95%, so a change that
makes the agent worse fails before it ships. It needs an `ANTHROPIC_API_KEY` repository secret
(Settings, Secrets and variables, Actions) and costs a few pence to a few pounds per run, so it
runs only when you start it by hand or on changes to the agent. To switch it on, copy it to
`.github/workflows/evals.yml`.
