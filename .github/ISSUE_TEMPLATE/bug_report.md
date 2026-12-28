---
name: Bug report
about: Report a reproducible BloodOS problem
title: ''
labels: ''
assignees: ''
---

## Problem

What did you expect, and what happened instead?

## Reproduction

1. Revision or release:
2. Setup and build commands:
3. Exact launch command and guest commands:
4. Host distribution, version, architecture, and CPU class:
5. QEMU version and configuration (CPU count, RAM, relevant devices), or hardware model:

If this concerns storage, state whether it uses a fresh data image and whether it
reproduces with `make test-storage` or the recovery test. Do not attach your data image.

## Evidence

Include relevant serial output, error text, or a screenshot and list checks run.
Redact private paths, usernames, serial numbers, credentials, and personal data.
For hardware reports, only include device details needed to reproduce the issue.
