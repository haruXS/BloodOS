# Contributing to BloodOS

BloodOS is an experimental x86-64 UEFI OS. Small fixes, reproducible bug reports,
and documentation improvements are welcome. For a large design change, open an
issue describing the problem and proposed approach before implementing it.

## Build and check

Use the host requirements and setup commands in [scripts/README.md](scripts/README.md).
Run commands from the repository root:

```sh
./scripts/setup-tools.sh
make
make audit
make test
```

Run the tests relevant to your change as well. For example, storage changes need
`make test-storage` and `python3 scripts/test-storage-recovery.py`; user-mode or
ELF-loader changes need `make test-user` and `make test-elf`. See the Makefile and
scripts documentation for the available checks. Report any checks you could not
run, including the reason. QEMU results do not establish real-hardware support.

## Changes and pull requests

- Keep changes focused and follow the surrounding Blood, C, assembly, Python,
  or shell style. Explain low-level invariants and hardware assumptions in code.
- Add a regression check when changing behavior that can be tested reliably.
- Update documentation when commands, formats, supported behavior, or limits change.
- Describe the problem, resulting behavior, and validation in the pull request.
- Keep build outputs, disk images, caches, and machine-specific files out of commits.
  Do not include credentials, private logs, or copied third-party code without its
  source and license information.

## Reporting a bug

Include the revision, host distribution and architecture, setup/build commands,
QEMU or hardware configuration, expected result, actual result, and the smallest
reproduction you can provide. Attach only the relevant redacted serial output or
screenshot. Review logs for usernames, local paths, device identifiers, and data
from your disk images before sharing them. Do not upload a personal data image.

Use regular image files for storage tests and keep a backup of valuable data.
The project is experimental; isolation and persistence are not production guarantees.
