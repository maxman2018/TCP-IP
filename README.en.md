# TCP/IP Workbench

![TCP/IP Workbench](docs/assets/banner.svg)

![Python: 3.13](docs/assets/badge-python.svg) ![Transport: TCP/TLS](docs/assets/badge-transport.svg) ![Database: MySQL](docs/assets/badge-database.svg) ![Knowledge: SQLite](docs/assets/badge-knowledge.svg) ![Target: Windows](docs/assets/badge-target.svg)

[繁體中文](README.md) | English

**Network Programming — Course Final Project**

A Python TCP socket service with TLS and JSON framing, operated through a Flask web interface.

> In development: Types 1, 2 and 4 passed limited local integration acceptance. Type 3 is pending integration and disabled. A Windows EXE candidate and real Chromium non-chat acceptance are available; clean-machine acceptance and formal release remain pending.

[Quick start](docs/QUICKSTART.md) · [Architecture](#architecture) · [Documentation](docs/README.md) · [Releases](https://github.com/NLight41/TCP-IP_homework/releases)

## Downloads

| Edition | Purpose | Status |
| --- | --- | --- |
| Windows integration | Real TCP/TLS, SQLite; separate local MySQL installation | CI candidate built; not released |
| Windows Preview | Isolated synthetic demonstration, no MySQL | CI packaging evidence exists; release pending |
| Source | Local development and testing | Available on the integration branch |

## Features

| Type | Feature | Status |
| --- | --- | --- |
| 1 | Registration, login, logout and MySQL membership | Limited integration passed |
| 2 | TCP/IP and Python knowledge search, encyclopedia and dictionary | SQLite and TLS search integration passed |
| 3 | Real-time TCP chat | Pending; disabled |
| 4 | Password generation, AES encryption/decryption, SHA-256/512, Base64 and password rule checks | Limited integration passed |

## Architecture

```mermaid
flowchart LR
 B[Browser] -->|Local HTTP| W[Flask]
 W -->|Persistent TCP/TLS NDJSON| S[Async TCP Server]
 S --> A[Membership] --> M[(MySQL)]
 S --> K[Knowledge search] --> D[(SQLite)]
 W -->|Read-only encyclopedia| D
 S --> C[Cryptography]
 S -. Pending .-> T[TCP chat]
```

The browser uses local HTTP; service requests travel through TCP/TLS. Encyclopedia browsing reads the same trusted local SQLite file. Membership and knowledge storage are separate. The integration includes certificate and hostname verification, server-side sessions, bounded frames and connections, deadlines and operation allowlists.

## Quick start

Use Python 3.13, local MySQL (8.4 in CI) and a modern browser. The source launcher candidate assigns local HTTP and TCP/TLS ports automatically; local MySQL is separately installed and runs on port 3306 by default. Follow the [Windows source setup guide (Traditional Chinese)](docs/QUICKSTART.md). Do not disable TLS verification or use a root database account.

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

The real-browser test ran on Linux only. These results do not establish real MySQL in the frozen Windows app, native GUI/clean-machine acceptance, chat integration or public deployment readiness.

## Course acceptance

[Requirements traceability and final acceptance](docs/acceptance/README.md) (draft, Traditional Chinese; formal acceptance pending).

## Engineering history

[Engineering history, original frontend logs and test evidence](docs/engineering/README.md) (Traditional Chinese). Fixed revisions and negative results are retained; public access requires security review.

## Documentation and team

See the [documentation center](docs/README.md), [backend guide](server/README.md), [changelog](CHANGELOG.md) and [security policy draft](SECURITY.md). Detailed guides are currently in Traditional Chinese.

Types 1, 3 and 4 are based on peer-contributed backend modules; Type 2, frontend and non-chat integration are maintained by the frontend contributor. Team names, final attribution and licensing require group confirmation. Source visibility is not an open-source license. Public release requires security review and team approval.
