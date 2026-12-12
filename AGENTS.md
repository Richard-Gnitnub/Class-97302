# Class 97302 engineering repository

Keep this repository private. Submit changes to `main` through a feature branch and pull request for the owner to review.

Read the R13 manifest and requirements before changing geometry, tolerances or manufacturing operations. Preserve imported source bytes. Record each deliberate change with a new revision and link its design requirement, native model, manufacturing output and verification evidence. Use reproducible negative tests for failures that a normal check could miss.

Run `locomotive-regression` on the exact checkout. Keep the separate CAD, manufacturing and physical evidence. Record missing physical evidence as `BLOCKED` or `NOT RUN`. A successful digital job permits review of the evidence and does not approve a print, fit or running trial.
