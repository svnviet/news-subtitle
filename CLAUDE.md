<!-- obskit:begin -->
## Observability (svn-obskit)

This service reports to the OBS platform through `svn-obskit` (`import svn_obskit`).
When you add or change code for services, workers, jobs, workflows/steps, logging, tracing or metrics,
use the `obs-integration` skill (`.claude/skills/obs-integration/`): it explains how to classify what the
code does and which SDK call reports it. Configure via `OBSKIT_*` env vars; never hard-code the API key.
<!-- obskit:end -->
