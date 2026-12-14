#!/usr/bin/env python3
"""Build the sunstone-patched NyaZygisk module zip.

Starts from the official upstream release zip and changes exactly two
entries: sepolicy.rule (adds the late-load accept rule) and its .sha256
sidecar. Everything else is copied byte-for-byte.

Usage:
    python build_patched_zip.py <upstream.zip> <output.zip>

The added rule fixes the late-load daemon (u:r:init:s0) spinning on
accept() of the companion socket: SELinux denied
    allow init zygote unix_stream_socket accept
because on a normal boot the daemon runs in the ksu domain and the
upstream rule set never needed it. Note: no semicolons anywhere, the
ksud sepolicy parser splits on them.
"""
import hashlib
import sys
import zipfile

RULE = (
    b"\n# sunstone late-load fix (no semicolons allowed in this file)\n"
    b"# daemon runs in init domain and must accept the zygote companion socket\n"
    b"allow init zygote unix_stream_socket accept\n"
)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src_path, dst_path = sys.argv[1], sys.argv[2]

    with zipfile.ZipFile(src_path) as zin:
        rule = zin.read("sepolicy.rule")
        if b"allow init zygote unix_stream_socket accept" in rule:
            print("rule already present in upstream zip; copying unchanged")
            patched_rule = rule
        else:
            patched_rule = rule.rstrip(b"\n") + b"\n" + RULE
        sidecar = sha256_hex(patched_rule).encode("ascii")

        with zipfile.ZipFile(dst_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "sepolicy.rule":
                    data = patched_rule
                elif item.filename == "sepolicy.rule.sha256":
                    data = sidecar
                # Preserve per-entry metadata where it matters.
                info = zipfile.ZipInfo(item.filename, date_time=item.date_time)
                info.compress_type = item.compress_type
                info.external_attr = item.external_attr
                info.internal_attr = item.internal_attr
                info.create_system = item.create_system
                zout.writestr(info, data)

    with zipfile.ZipFile(dst_path) as z:
        bad = z.testzip()
        assert bad is None, f"corrupt entry: {bad}"
        new_rule = z.read("sepolicy.rule")
        new_sidecar = z.read("sepolicy.rule.sha256").decode("ascii").strip()
        assert new_sidecar == sha256_hex(new_rule), "sidecar mismatch"
        assert b"allow init zygote unix_stream_socket accept" in new_rule
    print(f"built {dst_path} (entries={len(z.infolist())}, sepolicy sha256={new_sidecar})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
