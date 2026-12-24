# TCP/IP Workbench

![TCP/IP Workbench](docs/assets/banner.svg)

![Python: 3.13](docs/assets/badge-python.svg) ![Transport: TCP/TLS](docs/assets/badge-transport.svg) ![Database: MySQL](docs/assets/badge-database.svg) ![Knowledge: SQLite](docs/assets/badge-knowledge.svg) ![Target: Windows](docs/assets/badge-target.svg)

[繁體中文](README.md) | English

**Network Programming — Course Final Project**

A Python TCP socket service with TLS and JSON framing, operated through a Flask web interface.

> All four types are integrated locally. The final candidate branch is `0.1.0_final`. The existing [LCM-001B private demonstration prerelease](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001b-demo-9eafa8ca7285) is available for limited demonstration; teacher-machine acceptance remains pending.

[Quick start](docs/QUICKSTART.md) · [Architecture](#architecture) · [Documentation](docs/README.md) · [Releases](https://github.com/NLight41/TCP-IP_homework/releases)

## Release and acceptance status (2026-12-24)

REL-002B-R3 security hardening is included in the private merge candidate; public distribution is not approved. Full history, school documents, personal data, evidence, artifacts and contributor rights require review. Do not publish a repository mirror, full source ZIP or complete history without approval. See [SECURITY.md](SECURITY.md).

## Downloads

| Edition | Purpose | Status |
| --- | --- | --- |
| Windows integration | Real TCP/TLS, SQLite; managed or external MySQL | LCM-001B private prerelease (not a new release from this branch) |
| Windows Preview | Isolated synthetic demonstration, no MySQL | CI packaging evidence exists; release pending |
| Source | Local development and testing | Available for limited local testing |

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

REL-002B-R3 fixed runtime source: `9b1a1532c9ba2bd58a2fde04b0d01477aaf2d056`. All four workflows succeeded; subsequent report, documentation and workflow-trigger changes do not establish a new tested result.

| Verification | Fixed runtime revision result |
| --- | --- |
| [Security gate](https://github.com/NLight41/TCP-IP_homework/actions/runs/51505485490) | 19/19; historical preflight remains BLOCKED |
| [Python, JavaScript, real Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/51505485577) | 737 discovered (734 PASS, 3 Windows-only SKIP); 24/24 JS; 2/2 E2E |
| [Preview browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/51505485592) | 4/4 jobs; 40/40 tests |
| [Windows package](https://github.com/NLight41/TCP-IP_homework/actions/runs/51505485508) | 37/37 native tests; frozen import/cache restart exit 0; publication skipped |

Clean-machine GUI, teacher-machine acceptance and public-distribution review remain pending.

## Course acceptance

[Requirements traceability and final acceptance](docs/acceptance/README.md) (Traditional Chinese; formal acceptance pending). The [final written report](TCPIP多功能網路整合平台_期末專題書面報告.pdf) retains attribution and personal data for authorized private course review only.

## Engineering history

[Engineering history, original frontend logs and test evidence](docs/engineering/README.md) (Traditional Chinese). Fixed revisions and negative results are retained; public access requires security review.

## Documentation and team

See the [documentation center](docs/README.md), [backend guide](server/README.md), [changelog](CHANGELOG.md) and [security policy draft](SECURITY.md). Detailed guides are currently in Traditional Chinese.

Types 1, 3 and 4 are based on peer-contributed backend modules; Type 2, frontend and non-chat integration are maintained by the frontend contributor. Team names, final attribution and licensing require group confirmation. Source visibility is not an open-source license. Public release requires security review and team approval.

LCM-001B prerelease: use the running local MySQL service without downloading vendor binaries; adopt an existing least-privilege account or explicitly create new targets, store only application credentials with user-scope Windows DPAPI. [Published after all CI gates](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001b-demo-9eafa8ca7285); manual Windows GUI verification remains pending.
