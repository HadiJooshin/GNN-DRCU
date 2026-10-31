# Router snapshot

`src/` is a copy of `/home/hadi/drcu/src` (Dr. CU 2.0 with the D0–D10 instrumentation), which is not under version control itself. Rsyn (`/home/hadi/drcu/rsyn`) is unmodified upstream and not copied. Dr. CU is distributed under the CU-SD license in `LICENSE`.

- Tag `router-baseline`: the source exactly as used for the existing run0712–run0723 runs (sha256 manifest in `../provenance/router_src_manifest.sha256`).
- Later commits add dump-only hooks behind flags, with no routing changes (see `../LOG.md`).

Rebuild: `cd /home/hadi/drcu/build && make -j8 ispd19dr` (CMake home is `/home/hadi/drcu/src`).
