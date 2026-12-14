# NyaZygisk (sunstone late-load patch)

A patched build of [NyaZygisk](https://github.com/HSSkyBoy/NyaZygisk) for
KernelSU **LKM late-load** (temporary root) on the Redmi Note 12 / Note 12R Pro
(`sunstone`, kernel 5.4.289-qgki).

Base version: **NyaZygisk v2.7** (`v2.7` tag, commit `1bb0d70`,
release zip `NyaZygisk-v2.7-439-release.zip`).
License: GPL-3.0 (see `upstream-src/LICENSE`). This is a downstream
modification; all upstream code remains under its original license terms.

## Why this patch exists

On a normal KernelSU boot the NyaZygisk daemon (`zygiskd64`) runs in the
`ksu` SELinux domain. In late-load (temporary root) mode it instead runs in
the **`init` domain**, where SELinux denies its `accept()` on the companion
socket:

```text
avc: denied { accept } for comm="zygiskd64"
  scontext=u:r:init:s0 tcontext=u:r:zygote:s0 tclass=unix_stream_socket
```

`accept()` returning `EACCES` in a tight loop makes the daemon spin at
~100% CPU while flooding logcat (and any log mirror) with
`Failed to accept incoming connection: Permission denied`. One rule fixes it:

```text
allow init zygote unix_stream_socket accept
```

That is the **only** change versus upstream (see `patches/`). It was verified
on device: applying it live via `ksud sepolicy patch` stops the spin
immediately (pending `SYN-SENT` entries drain, error count goes to zero),
and a cold boot with the rule in `sepolicy.rule` stays clean.

> `sepolicy.rule` must not contain semicolons anywhere, comments included:
> ksud splits the file on both newlines and semicolons.

## Layout

| Path | Contents |
|---|---|
| `dist/NyaZygisk-v2.7-sunstone1-release.zip` | Ready-to-flash patched module zip (identical to upstream except `sepolicy.rule` + its `.sha256` sidecar) |
| `patches/0001-sepolicy-allow-init-zygote-accept.patch` | Unified diff of the source change (`module/src/sepolicy.rule`) |
| `scripts/build_patched_zip.py` | Rebuild the patched zip from a stock upstream release zip |
| `scripts/install.ps1` | Push + install via `ksud` (Windows/PowerShell) |
| `upstream-src/` | Full upstream source snapshot at `v2.7` (`1bb0d70`, submodules included) with the patch already applied to `module/src/sepolicy.rule` |

## Build the patched zip from a new upstream release

```powershell
python scripts/build_patched_zip.py <upstream-release.zip> <output.zip>
```

The script copies every entry byte-for-byte except `sepolicy.rule` (rule
appended) and `sepolicy.rule.sha256` (recomputed), then verifies the result.

To refresh the source snapshot for a new upstream tag: replace
`upstream-src/` with a fresh checkout of that tag (including submodules),
re-apply `patches/*.patch` (`git -C upstream-src apply ../patches/*.patch`),
rebuild the zip, and bump the `sunstone<N>` suffix.

## Install

```powershell
powershell -File scripts/install.ps1                  # default serial cec322d21222
powershell -File scripts/install.ps1 -Serial <serial> # other device
```

Or manually:

```powershell
adb push dist/NyaZygisk-v2.7-sunstone1-release.zip /data/local/tmp/nya.zip
adb shell "su -c '/data/adb/ksud module install /data/local/tmp/nya.zip'"
adb reboot
```

Notes:

- Install **only one** Zygisk provider at a time (uninstall/disable
  OnyxZygisk, NeoZygisk, ReZygisk, Zygisk Next first).
- In late-load mode the installer hot-installs and rearms the monitor; a
  reboot is still recommended for a clean cold-boot verification.
- The companion Sunstone Manager additionally disables the `sulog` kernel
  feature after late-load (its logger has the same init-domain write
  problem). That fixup lives in the manager, not in this module.

## Verify on device

```sh
# status written by the daemon itself
cat /data/system_de/nyazygisk/module.prop
# expect: description=[Monitor: OK, NyaZygisk 64-bit: OK] ...
#         zygote_64_status=injected, daemon_64_status=running

# no accept spin anymore
logcat -d -t 200 | grep -c 'Failed to accept incoming connection'   # expect 0
ps -A | grep zygiskd64                                              # idle, not R state
```

## Known limits in late-load mode

- **Vector (Xposed) system_server activation races**: Vector's native lib
  polls the `serial_vector` binder for only ~10 s on injection; in late-load
  the daemon (`vectord`) becomes ready roughly a minute after the injection
  rearm, so the framework aborts activation for that boot. This is
  provider-independent (any late-load Zygisk provider hits it) and was
  verified with Vector v2.2. The provider itself (injection, daemon,
  module loading) works.
  Sequencing experiments on sunstone (2026-12): restarting `system_server`
  once after `vectord` was already running (manager hook, 55) — `vectord`
  survives, reconnects, but logs `No response from bridge, retrying...`
  then `No Vector module reached system_server`; a second restart after
  the daemon settled gave the identical result. Verified with both the
  v2.2 stable (3080) and canary (3120) Vector builds: the bridge handshake
  never completes for a rearmed `system_server` in late-load mode, so
  Vector is left disabled on sunstone.
  The Debug build (3080) additionally shows `vectord` restarting
  `system_server` itself on bridge failure (`Failed to inject
  VectorService into system_server` -> `Restarting system_server...`,
  ~9 s cycle until it gives up), which is why any sequencing attempt
  manifests as repeated UI restarts. NeoZygisk/ReZygisk use the same
  ptrace-rearm model and would hit the same bridge wall.
- OnyxZygisk is not usable here: its loader path requires zygote to read
  the library under `/data/adb`, which SELinux denies in this environment.
