"""Scan a clean checkout. Report locations only, never matching text."""
import hashlib
import os
import re
import subprocess
from pathlib import Path

RULES = {
    "private repository": rb"wzrd[-]final",
    "internal spec": rb"packages/twzrd-agent-intel/docs/DECISION_OUTCOME_ATTESTATION_V1_SPEC[.]md",
    "developer path": rb"(?<![\w.}])/(?:home|users|root)/[\w.-]+/",
    "local keypair": (
        rb"(?:^|/)(?:swarm-keys|keypairs?)/"
        # Match concrete local storage, not portable CLI defaults or API routes.
        rb"|(?:^|[^\w])(?:[.~]|[.][.]|/(?:tmp|var|opt|srv|mnt|etc|private|run)|[A-Z]:)/"
        rb"(?:[\w.-]+/)*(?:[\w.-]*keypair[\w.-]*|agent-[0-9]+|wallet|signer)[.]json\b"
    ),
}
PATTERNS = {name: re.compile(regex, re.I) for name, regex in RULES.items()}

# Only the deployed security.txt policy and source_code lines, including
# their exact bytes (without LF). A move or edit requires fresh review.
LEDGER = "programs/evidence-ledger/src/lib.rs"
HELD = {
    44: "a3f7d8ec2cf1d00a887d36de476a27e9dbd7f6a9b700b0502f9257a498efdada",
    46: "22263ab40ede826f1a450c85b7056d5d53fe70cb8f6a91a41eeab82373a058c4",
}


def violation(path, number, line):
    normalized = line.replace(b"\\", b"/")
    for name, pattern in PATTERNS.items():
        if pattern.search(normalized):
            if path == LEDGER and number in HELD and hashlib.sha256(line).hexdigest() == HELD[number]:
                continue
            return name
    return None


def main():
    failed = False
    entries = subprocess.check_output(["git", "ls-files", "-z", "--stage"])
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, raw = entry.split(b"\t", 1)
        path = Path(os.fsdecode(raw))
        # Check filenames too. Never follow a tracked symlink outside the checkout.
        reason = violation(str(path), 0, raw)
        if reason:
            print(f"{ascii(str(path))}: {reason} in filename")
            failed = True
        if metadata.startswith(b"160000 "):  # gitlink, no file content
            continue
        data = os.readlink(raw) if path.is_symlink() else path.read_bytes()
        for number, line in enumerate(data.split(b"\n"), 1):
            reason = violation(str(path), number, line)
            if reason:
                print(f"{ascii(str(path))}:{number}: {reason}")
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
