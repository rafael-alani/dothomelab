---
name: engineering-check
description: Test an architecture decision or diagnose a change in the current project.
---
Identify the exact checkout, revision, runtime and user action. State what is reachable. If a target is absent, give a precise repro for the operator and use an isolated fixture where possible.

Before editing, trace a request from entry point to state owner. Check the nearest test and local instructions. For infrastructure, map every writer, durable mount, backup boundary and recovery step first. Keep production credentials outside tools and logs.

Capture the failure or baseline. Change one component. Rerun the same check, a regression case and the user journey. For performance claims, hold workload, resources and measurement window fixed. Report observed deltas, expected effects, missing evidence and how to undo code and data changes separately.
