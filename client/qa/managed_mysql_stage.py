"""Technical preparation only: verify pinned official ZIP and detached signature."""
import argparse
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

from client.managed_mysql import digest
from client.managed_archive import ARCHIVE, TOP, archive_entries, extract_archive, write_manifest

OFFICIAL_MD5 = "d05e97a33b1bb0f49d88f09447bc3f9c"
FINGERPRINT = "BCA43417C3B485DD128EC6D4B7B3B788A8D3785C"


def verify_signature(archive, signature, key):
    """Use a fresh GPG keyring, match full pinned signer fingerprint."""
    if archive.name != ARCHIVE:
        raise ValueError("unexpected archive filename")
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != OFFICIAL_MD5:
            raise ValueError("official archive checksum mismatch")
    with tempfile.TemporaryDirectory(prefix="mysql-gpg-") as home:
        # Git for Windows may supply MSYS GPG rather than native Gpg4win.
        # Relative paths and stdin avoid drive-letter/backslash interpretation
        # and work even when inputs are on different volumes.
        opts = ["gpg", "--homedir", ".", "--batch", "--no-tty", "--no-auto-key-retrieve"]
        with key.open("rb") as supplied:
            subprocess.run([*opts, "--import"], cwd=home, stdin=supplied,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=30)
        shutil.copyfile(signature, Path(home) / "signature.asc")
        with archive.open("rb") as supplied:
            result = subprocess.run([*opts, "--status-fd", "1", "--verify", "signature.asc", "-"],
                                    cwd=home, stdin=supplied, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, timeout=120, text=True)
        tokens = [line.split() for line in result.stdout.splitlines() if line.startswith("[GNUPG:] ")]
        valid = [t for t in tokens if len(t) >= 3 and t[1] == "VALIDSIG"]
        if (result.returncode != 0 or len(valid) != 1 or FINGERPRINT not in (valid[0][2], valid[0][-1])
                or any(len(t) >= 2 and t[1] in {"EXPKEYSIG", "EXPSIG", "REVKEYSIG", "BADSIG", "ERRSIG", "KEYEXPIRED"} for t in tokens)):
            raise ValueError("signature verification failed")
    return digest(archive)


def stage(archive, signature, key, output):
    if output.exists():
        raise ValueError("destination exists")
    sha = verify_signature(archive, signature, key)
    # Stage and verify entirely in disposable sibling directory before promotion.
    with tempfile.TemporaryDirectory(prefix="mysql-verify-", dir=output.parent) as tmp:
        root = Path(tmp) / "mysql"
        extract_archive(archive, root)
        write_manifest(root, sha)
        os.rename(root, output)
    return sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "signature", "key", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    try:
        sha = stage(args.archive, args.signature, args.key, args.output)
        print("MYSQL_RUNTIME_STAGE_PASS " + sha, flush=True)
        return 0
    except Exception as exc:
        # Only fixed local diagnostic codes; never echo vendor output or paths.
        known = {"destination exists", "unsafe archive path", "archive layout",
                 "duplicate archive entry", "archive bounds", "archive path conflict",
                 "missing server binary", "unexpected archive filename",
                 "official archive checksum mismatch", "signature verification failed"}
        detail = str(exc).replace(" ", "_").upper() if type(exc) is ValueError and str(exc) in known else type(exc).__name__
        print("MYSQL_RUNTIME_STAGE_BLOCKED " + detail, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
