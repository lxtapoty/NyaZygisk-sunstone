#!/usr/bin/env python3
"""Validate the patched sunstone NyaZygisk module zip before release."""
import hashlib
import sys
import zipfile


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <module.zip>")
        return 2
    path = sys.argv[1]
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad is not None:
            raise SystemExit(f"corrupt zip entry: {bad}")
        names = set(z.namelist())
        prop = z.read("module.prop").decode("utf-8", "replace")
        if "author=JingMatrix, NkBe" not in prop:
            raise SystemExit("module.prop author must remain JingMatrix, NkBe")
        rule = z.read("sepolicy.rule").decode("utf-8", "replace")
        if "allow init zygote unix_stream_socket accept" not in rule:
            raise SystemExit("missing sunstone late-load accept rule")
        for name in sorted(names):
            if name.endswith("/") or name.endswith(".sha256"):
                continue
            side = name + ".sha256"
            if side in names:
                want = z.read(side).decode("ascii", "replace").strip()
                got = hashlib.sha256(z.read(name)).hexdigest()
                if got != want:
                    raise SystemExit(f"sha256 mismatch: {name}")
    print(f"OK {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
