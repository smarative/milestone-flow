# Known limits

Read this before relying on the skill for important work.

- **These are instructions, not enforcement.** An agent can still miss a rule. The skill does not block commands, writes or deployments. Use your host's permissions for that.
- **Independent QA is fresh eyes, not proof.** A reviewer in a new context can share the builder's blind spots, especially on the same model.
- **Timing is workload dependent.** In five paired synthetic long-tracker trials of the grouped instructions, median time to the first task action was about 0.7% longer than with 0.3.1. The host requested the whole tracker alongside the skill. A smaller required reading path does not predict faster execution. We have not shown that the skill reduces cost, time or tokens, or improves results compared with working without it. It adds process, and suits work where losing track or accepting something untested is expensive.
- **Archiving a long tracker is a judgment call.** The agent offers to move history into an archive and asks first. It decides what is still open, so check its report. The archive is a full copy, and copying it back undoes the change.
- **Rework has no round limit.** If a review keeps failing, you decide when to stop or change approach.
- **Evidence is local files.** If your repository ignores the evidence folder, Git does not back it up. Keep secrets and personal data out of it.
- **No runtime footprint.** The skills are inert instruction text plus a Python script the agent runs on demand: no background processes, no network calls, no telemetry. A resolver run takes a fraction of a second. Evidence size depends on the number of revisions, native captures, logs and reproduction inputs retained.
- **`milestone-staffing` is beta.** Its resolver has unit tests, but it has had little use on live hosts. It checks the inputs the agent wrote down; it cannot confirm they describe your host correctly, or that the dispatch matched the plan.
- **The add-on needs a clean tracker.** Its validator reads the whole tracker and rejects loose `model:effort` mentions outside a `lanes:` line or a generated block. A long project whose history is full of them cannot use the add-on on that file until its history is archived. The core skill is not affected.
