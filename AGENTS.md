# Working on Class 97302

Use the [project profile](.agents/skills/PROJECT_PROFILE.md) for the current model, editable construction, interface checks and handoff location.

- Use [br-model-workflow](.agents/skills/br-model-workflow/SKILL.md) to start, resume or hand over a modelling task.
- Use [br-freecad-modelling](.agents/skills/br-freecad-modelling/SKILL.md) when changing geometry.
- Use [br-model-check-and-deliver](.agents/skills/br-model-check-and-deliver/SKILL.md) to inspect a change or prepare manufacturing files.

Keep the delivered R13 files under `sources/` intact. Use a feature branch from current `main` and open a pull request. Merge after `locomotive-regression` passes on a branch up to date with `main` and review conversations are resolved. The owner can review and merge their own pull requests.

Read the R13 manifest and the relevant requirements before changing geometry, tolerances or manufacturing operations. Record a deliberate design change as a new revision with its requirement, native model, affected manufacturing output and verification evidence. Use a focused negative test for failures a normal check could miss. Keep CAD, manufacturing and physical records distinct, with missing physical evidence marked `BLOCKED` or `NOT RUN`.
