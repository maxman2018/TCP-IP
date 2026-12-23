# TCP/IP Workbench

![TCP/IP Workbench](docs/assets/banner.svg)

![Python: 3.13](docs/assets/badge-python.svg) ![Transport: TCP/TLS](docs/assets/badge-transport.svg) ![Database: MySQL](docs/assets/badge-database.svg) ![Knowledge: SQLite](docs/assets/badge-knowledge.svg) ![Target: Windows](docs/assets/badge-target.svg)

[繁體中文](README.md) | English

**Network Programming — Course Final Project**

A Python TCP socket service with TLS and JSON framing, operated through a Flask web interface.

> All four types are integrated locally. P0-003 has passed native CI and is published as a prerelease; user chat acceptance passed. [LCM-001 presentation prerelease](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001-demo-cccab83fa26c) passed CI and is published; clean-machine GUI acceptance remains pending.

[Quick start](docs/QUICKSTART.md) · [Architecture](#architecture) · [Documentation](docs/README.md) · [Releases](https://github.com/NLight41/TCP-IP_homework/releases)

## Release and acceptance status (2026-12-24)

Earlier LCM-001 / LCM-001B course demonstration prereleases are retained as historical evidence; they do not grant public-source distribution rights for current development. REL-002B-R2 is an isolated security candidate, **not merged and not approved for public distribution**. The complete Git history, school documents, evidence logs, workflow artifacts, dependencies, and contributor licensing still require review. Do not publish a repository mirror, full source ZIP, or complete history without approval. See [SECURITY.md](SECURITY.md).

## Downloads

| Edition | Purpose | Status |
| --- | --- | --- |
| Windows integration | Real TCP/TLS, SQLite; managed or external MySQL | LCM-001 prerelease published |
| Windows Preview | Isolated synthetic demonstration, no MySQL | CI packaging evidence exists; release pending |
| Source | Local development and testing | Available on the integration branch |

## Features

| Type | Feature | Status |
| --- | --- | --- |
| 1 | Registration, login, logout and MySQL membership | Limited integration passed |
| 2 | TCP/IP and Python knowledge search, encyclopedia and dictionary | SQLite and TLS search integration passed |
| 3 | Real-time TCP chat | Integrated; optional disabled fallback |
| 4 | Password generation, AES encryption/decryption, SHA-256/512, MD5 (education), Base64 and password rule checks | Limited integration passed |

## Architecture

```mermaid
flowchart LR
 B[Browser] -->|Local HTTP| W[Flask]
 W -->|Persistent TCP/TLS NDJSON| S[Async TCP Server]
 S --> A[Membership] --> M[(MySQL)]
 S --> K[Knowledge search] --> D[(SQLite)]
 W -->|Read-only encyclopedia| D
 S --> C[Cryptography]
 S --> T[TCP chat]
```

The browser uses local HTTP; service requests travel through TCP/TLS. Encyclopedia browsing reads the same trusted local SQLite file. Membership and knowledge storage are separate. The integration includes certificate and hostname verification, server-side sessions, bounded frames and connections, deadlines and operation allowlists.

## Quick start

Extract the full Windows release ZIP and run TCPIP-Workbench.exe. Managed MySQL uses a separate verified runtime and persistent local data; same-version application updates do not redownload the MySQL ZIP. External local MySQL is optional. Follow the [Windows source setup guide (Traditional Chinese)](docs/QUICKSTART.md). Do not disable TLS verification or use a root database account.

## Source layout

| Path | Purpose |
| --- | --- |
| [client/](client/) | Flask, UI, TCP client, knowledge assets and tests |
| [server/](server/) | TCP server and service modules |
| [common/](common/) | Shared utilities |
| [security_transport/](security_transport/) | TLS and framing |
| [protocol.json](protocol.json) | Shared draft, not the complete integration contract |
| [docs/](docs/) | Documentation |
| [.github/workflows/](.github/workflows/) | CI and packaging |
| [ui_source/](ui_source/) | UI source handoff |

## Verification

Real-browser tested revision: `4fa6088aabf211c6ded21d67573a58cbddd598f1`; Windows EXE built from `36d2e75a943a54ae64d27bc309a1f0246e89cdee` (only test and log changes between the two).

| Test | Result |
| --- | --- |
| Real MySQL/TLS/SQLite/crypto/Flask integration | 4/4 |
| Python regression (includes integration and launcher tests) | 664/664 |
| Real Chromium/MySQL non-chat DOM scenario | 1/1 |
| Windows frozen asset/import smoke | PASS_LIMITED |
| JavaScript | 22/22 |
| Preview browser E2E | 40/40 |
| CI jobs | 5/5 successful |

[Real Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070801) · [Preview browser evidence](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070817) · [Windows package receipt](client/docs/nonchat-pkg003-receipt.json)

The table above records **older fixed-commit acceptance evidence**, not current CI results for REL-002B-R2. Its original Linux-browser scope did not establish full frozen Windows GUI or clean-machine acceptance or public deployment readiness. Subsequent Type 3 and LCM-001B evidence is recorded separately; do not infer the newest integration status solely from this historical table.

## Course acceptance

[Requirements traceability and final acceptance](docs/acceptance/README.md) (draft, Traditional Chinese; formal acceptance pending).

## Engineering history

[Engineering history, original frontend logs and test evidence](docs/engineering/README.md) (Traditional Chinese). Fixed revisions and negative results are retained; public access requires security review.

## Documentation and team

See the [documentation center](docs/README.md), [backend guide](server/README.md), [changelog](CHANGELOG.md) and [security policy draft](SECURITY.md). Detailed guides are currently in Traditional Chinese.

Types 1, 3 and 4 are based on peer-contributed backend modules; Type 2, frontend and non-chat integration are maintained by the frontend contributor. Team names, final attribution and licensing require group confirmation. Source visibility is not an open-source license. Public release requires security review and team approval.

LCM-001B prerelease: use the running local MySQL service without downloading vendor binaries; adopt an existing least-privilege account or explicitly create new targets, store only application credentials with user-scope Windows DPAPI. [Published after all CI gates](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001b-demo-9eafa8ca7285); manual Windows GUI verification remains pending.
