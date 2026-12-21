# DEP-002 — Launcher managed MySQL candidate

2026-12-21 · base `c8a3dcef470e432a84bf7f1a41c95bb25063243b`; original full runtime `75df8f1b1c7b141f35bb0dc20957c377f09ad057`. E01–E12 all PASS per user's Windows manual report (not an independently observed run). Managed deployment is a new candidate; do not transfer the earlier PASS to it.

## Scope

- Windows x64 only, portable MySQL Community 8.4.13.1 ZIP, no system service, no installer or administrator shell. Technical preparation verifies the official ZIP, published MD5, detached GPG signature and pinned full signer fingerprint, then records SHA-256 for every staged file. Launcher verifies the complete staged directory before executing it. The manifest is an integrity receipt, not independently signed application authenticity. Never stage unverified executables.
- Launcher looks for `runtime/mysql/mysql-runtime.json` beside EXE. If staged runtime exists, selects built-in mode and enables chat by default; otherwise defaults to explicit external mode (does not silently fall back on managed failure). Ordinary user needs no SQL, admin password, Python or command line once the verified runtime is prepared.
- Data is per Windows user under `%LOCALAPPDATA%/TCPIP-Workbench/managed-mysql-v1`, not in the program folder; external MySQL and data are not accessed or migrated. A byte-range file lock prevents competing owners. Fresh setup uses secure `--initialize`; the one-time startup init-file resets the root password, applies the same peer schema, creates the app account with SELECT/INSERT and a distinct local SHUTDOWN-only account. Random credentials are protected by user-scope Windows DPAPI; no credentials on command line, environment, browser or GUI logs. The init SQL file is temporarily plaintext inside the user's profile, removed after successful startup or normal failure; a crash can leave it until the next owner removes it. Root is not used in service runtime.
- Server starts explicitly on 127.0.0.1 on a dynamically selected port. X protocol, named pipe, shared memory, local infile, general/slow query log and binlog disabled; raw MySQL process output suppressed. Port selection is best effort; bind failure fails closed. Startup verifies instance UUID, data directory, shutdown account grants and existing app schema/grants before HTTP/TCP services. Job Object owns only launched child processes; on normal exit shutdown uses the instance identity and restricted account. Forced termination is explicitly reported; no global taskkill or service manipulation. Recovery never deletes database files or automatically reinitializes a partial instance.
- DPAPI cannot be decrypted by a different Windows user merely by copying data; moving/upgrading the database is a separate task. A failed/partial setup is retained and blocked for technical review rather than automatically overwriting anything.

## Preparation (technical group; not ordinary testers)

The release currently does **not** include or redistribute Oracle's MySQL ZIP, source distribution or VC++ runtime. Technical preparation takes the vendor's ZIP, detached signature and verified public key; see official references below. With GnuPG available, run the following from repository source using the actual verified inputs:

```
python -m client.qa.managed_mysql_stage --archive mysql-8.4.13.1-winx64.zip --signature mysql-8.4.13.1-winx64.zip.asc --key mysql-signing-key.gpg --output <Workbench>/runtime/mysql
```

The output directory must not exist; parent runtime directory must exist. No unverified bypass. This is a staging tool for maintainers, not an end-user requirement. When distributing a fully offline combined package, separately resolve source/license obligations, package integrity, VC++ 2019 prerequisite and clean-machine testing. Do not call the base EXE alone a standalone package.

## Tests and evidence

- Portable state/SQL/manifest/archive/coordination/entry tests: 14 PASS; 2 native Windows cases explicitly skipped locally. JS 23 PASS. Local partial checkout full discovery cannot complete (missing historical modules and dependencies); authoritative full suite in GitHub CI.
- Windows CI added: official ZIP GPG admission, real Windows managed MySQL source tests (first setup, both accounts, Type 2/3/4, restart persistence, exclusive owner, foreign listener collision, cancellation), then frozen EXE startup twice under disposable LocalAppData in foreign cwd. Vendor runtime is not uploaded. Existing external-only package artifact remains separate and backwards-compatible.
- P0 gates: actual Windows runner results, clean Windows on a second PC without installed MySQL, VC++ prerequisite admission and release/license review. Until these pass, use INT-002-A for reliable demonstration or a technically staged candidate explicitly labeled as such.

Official references (checked 2026-12-21):
- https://dev.mysql.com/doc/refman/8.4/en/windows-choosing-package.html
- https://dev.mysql.com/doc/refman/8.4/en/data-directory-initialization.html
- https://dev.mysql.com/doc/refman/8.4/en/resetting-permissions.html
- https://dev.mysql.com/doc/refman/8.4/en/windows-installation.html
- https://dev.mysql.com/doc/refman/8.4/en/checking-gpg-signature.html
- https://dev.mysql.com/downloads/mysql/8.4.html?os=3
- https://www.mysql.com/products/community/ and https://www.mysql.com/about/legal/licensing/oem/
- https://pyinstaller.org/en/latest/common-issues-and-pitfalls.html

### DEP-002-A-R1 signature preparation

Initial candidate `809f43e93b0d367c77a3a0eb4b5ef21afad11a6a`: frontend Browser E2E [PASS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50823891922), peer integration [PASS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50823891956), Windows packaging [FAIL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50823891847) after standard package upload, at the mandatory GnuPG setup step. Git for Windows GPG interpreted a Windows absolute homedir as an MSYS relative path. R1 uses relative homedir, stdin for key/archive and a local signature file; key retrieval is HTTPS with the same pinned full fingerprint, MD5 and verified detached signature. No bypass. Local boundary regression tests: 15 passed, 2 Windows-only skipped; actual vendor verification and Windows lifecycle still gated.

### DEP-002-A-R2 native failure diagnosis

R1 `6639b754949efba6acf5c3190106ab2eda25d727` [Windows CI](https://github.com/NLight41/TCP-IP_homework/actions/runs/50825077164): verified official MySQL archive and staged complete manifest (archive SHA-256 `b96b13299bd0e74deaf543ae77d7aea5dac57bfae24ae30902d8899912a43382`); ordinary EXE build PASS. Native 17 tests: 15 PASS, 1 FAIL (first initialization), 1 ERROR (test fixture used POSIX absolute path on Windows). R2 corrects the fixture; native test now waits for the final fixed failure code and on setup failure runs disposable ASCII/Unicode vendor initialize probes, reporting only exit code and MySQL numeric error identifiers. No root secret or raw vendor output emitted. Full lifecycle not yet accepted.

### DEP-002-A-R3 Windows path compatibility

R2 `e194f378864eea7532137efd7f704ae805625e74` [Windows CI 50825772546](https://github.com/NLight41/TCP-IP_homework/actions/runs/50825772546): official runtime verification PASS, 16 of 17 targeted tests PASS; first initialization failed with `MANAGED_INITIALIZE_FAILED`. Direct vendor probes with identical binary/flags/environment: ASCII data path exit 0; Unicode data path exit 1 (`MY-010119`, `MY-010460`, `MY-013236` among error IDs). R3 uses OS-provided ASCII short names only if proven to refer to the same existing path; on filesystems with no safe alias, admission fails before data-root creation with `MANAGED_ASCII_PATH_REQUIRED`. No relocation, junction, unsafe fallback or silent deletion. ASCII native lifecycle is tested separately; Unicode test accepts only actual alias lifecycle success or explicit clean refusal. Local tests 16 PASS / 3 native SKIP. Full runtime still awaits native CI, and clean-machine release must honor the path/VC++ limitations.

### DEP-002-A-R4 port-collision isolation

R3 `8885283c889210d785eb864fb657fe7f830e2998` [Windows CI 50826663019](https://github.com/NLight41/TCP-IP_homework/actions/runs/50826663019): 18/19 tests PASS, including actual Unicode short-path initialization/start/stop (`MANAGED_UNICODE_PATH_ALIAS_PASS`). In the ASCII integrated test, actual first setup, both logins, TCP chat, knowledge, hash, first clean stop and competing owner assertions had succeeded before the occupied foreign-listener probe failed with Winsock 10035; final restart assertions and frozen managed step did not run. R4 adds exclusive local bind preflight so a known occupied port is refused before spawn/authentication; verifies foreign listener received no connections and remains able to accept a new probe. A residual release-to-bind race still exists; ownership, process liveness and instance identity checks remain mandatory. Local 17 PASS / 3 native SKIP. Native R4 acceptance and offline release still gated.

### DEP-002-A-R4 limited native CI acceptance (2026-12-21)

Fixed runtime `0b1b1d34fb612a1809ef965965d6dd0864b7ea18` — all three workflows SUCCESS: [Windows managed package](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563399), [frontend browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563340), [peer integration](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563521). Windows job `156866063049`: official ZIP verified/staged SHA-256 `b96b13299bd0e74deaf543ae77d7aea5dac57bfae24ae30902d8899912a43382`; 20/20 targeted tests PASS (58.272 s), including true first setup, two accounts, actual TCP chat, SQLite knowledge, hash, restart persistence, competing owner and occupied-port no-connect isolation, Unicode short path lifecycle (`MANAGED_UNICODE_PATH_ALIAS_PASS`); frozen `--check-managed` first setup and restart both exited 0. Standard EXE artifact ID `17448503380`, outer digest `sha256:ef152931115eb1b964af053742a4b2e102fcd5e87d4afd4107b67a723c6ad532`, does NOT include vendor MySQL. Status `PASS_LIMITED_NATIVE_CI`; not a release approval or clean-machine GUI test. Remaining: redistribution/source/license and VC++ prerequisite handling, offline combined package and another standard-user Windows PC without installed MySQL, plus actual launcher UI manual acceptance. No main merge or existing DB migration.

## DEP-002-B application-only prerelease candidate (2026-12-21)

User approved a first-use official download plus local ZIP import instead of redistributing vendor binaries before license clearance. The Launcher defaults to managed mode. Explicit consent is required for network acquisition; cached or selected/bundled-by-operator official ZIP works offline. Pin is the independently GPG-verified R4 SHA-256 `b96b13299bd0e74deaf543ae77d7aea5dac57bfae24ae30902d8899912a43382`. The archive is retained under the per-user runtime cache and its member hashes are compared with the actual verified runtime on subsequent launches, including refusal of a forged local manifest. Extraction is staged/atomic, bounded, cancellable, no overwrite or unverified fallback. Actual vendor `--version` loader probe runs before DB initialization, outside the PyInstaller DLL directory; missing VC++ reports a dedicated code. User may open Microsoft's official installer download and must approve installation manually; no installer redistributed or silently elevated. Existing DPAPI-managed and external data remain separate and unmodified. On Windows CI test the actual HTTPS downloader, fresh frozen ZIP import, cached restart, vendor probe, R4 native lifecycle and complete regression. User authorization is for an application-only prerelease, only after exact-commit Windows, peer and frontend CI success. Clean standard-user PC GUI acceptance, fully offline vendor redistribution and VC++ install acceptance remain open. Local 29 PASS / 3 Windows-only SKIP; 12 new provisioning cases PASS.
