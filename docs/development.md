# Development

Node 22+ and pnpm through corepack. The Pi packages are peer dependencies, provided by
the Pi installation that loads the extension; the dev dependencies pin one version for
typechecking and tests.

```sh
corepack pnpm install --frozen-lockfile
corepack pnpm check      # strict typecheck + tests
```

## Running a checkout in Pi

For one session:

```sh
pi -e /path/to/pi-clm/index.ts
```

Or install the checkout in place, so edits apply on the next `/reload`:

```sh
pi install /path/to/pi-clm
```

Do not load pi-clm together with the original live-context extension; they share
session entry types.

## Offline Freehand smoke test

After the frozen install, run `python3 docs/examples/freehand_smoke.py`. It uses the pinned
Pi CLI with isolated temporary sessions and a scripted loopback provider. Verified with Pi
1.8.0: both short runs made one request. Both staged runs took three requests to read a
log, replace it with the exact finding and answer, plus one to resume. Switching Freehand
back to auto added a fifth request without a meter. Neither mode needed a summary.

## Comparing Freehand with auto

Use fresh sessions with identical model, effort, tools, task, window, Pi reserve and
steering. Change only `/clm config compaction auto` versus `freehand`. Try a short lookup
and a multi-stage investigation with large intermediate logs and an exact value needed
in the final answer. Check correctness first, including retention of that value.
Compare peak prompt size, cumulative input, cache reads, output, known cost, elapsed
time, voluntary edits and native fallback counts using session entries and `/clm`.
Report failures too. No edits on a short task can be correct. A scripted provider checks
request behavior but cannot establish real-model quality or savings.

## Releasing

1. Set `version` in `package.json` and merge to `main`.
2. Tag and push the tag:

   ```sh
   git tag v1.0.0 && git push origin v1.0.0
   ```

3. The `release` workflow runs the typecheck and tests, refuses a tag that does not match
   `package.json`, and publishes to npm. It uses no token: on npmjs.com the package
   names this repository and `release.yml` as a trusted publisher, which is what allows the
   workflow to publish `@lolipopshock/pi-clm`.

Users then install with `pi install npm:@lolipopshock/pi-clm`; the tarball is the TypeScript sources
(Pi loads them directly), the bundled steering brief and the docs.
