# FreeCAD runtime for R13

The original R13 assembly and export evidence use FreeCAD 1.1.4 at commit `4fd3bf320d9566a27e60069fc8387448aaa3a094`, OCCT 7.8.1 and Python 3.13.16. The workflow uses two Flathub content-addressed revisions for this build.

| Component | Flathub commit |
| --- | --- |
| `org.freecad.FreeCAD` x86-64 stable | `b7e0947f142c4e263d2cf950a7decb5a96f7243b0bf5adc9fda60d8e8d1eb811` |
| `org.kde.Platform` x86-64 6.11 | `2c059c881e5059ea801dc963cc970b83d775de03b98e9f570b31790e1f92ab5d` |

On Ubuntu CI, `scripts/install_ci_runtime.sh` installs the system Flatpaks and selects both exact commits. `scripts/freecad_runtime.sh` verifies both installed identities before use. It runs the pinned Python, native libraries and resource files directly on the runner. It relocates the compiled Flatpak `/app/share` path in a temporary FreeCAD library copy so the runner does not require nested sandbox namespaces. Installed files remain byte-preserved. Projects using the original Linux Mint runtime can run the same wrapper with these system Flatpak commits already installed.

```bash
bash scripts/freecad_runtime.sh -c 'import FreeCAD, Part, sys; print(FreeCAD.Version()); print(Part.OCC_VERSION); print(sys.version)'
```

The standard-library checks use CPython 3.12.3 in CI. Bambu Studio 2.9.2.62 is provenance for the supplied slice records. The workflow verifies each saved 3MF and the hash-bound historic slice record. Fresh slicing remains outside the current CI job.
