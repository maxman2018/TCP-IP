# TCP/IP Workbench

![TCP/IP Workbench](docs/assets/banner.svg)

![Python: 3.13](docs/assets/badge-python.svg) ![Transport: TCP/TLS](docs/assets/badge-transport.svg) ![Database: MySQL](docs/assets/badge-database.svg) ![Knowledge: SQLite](docs/assets/badge-knowledge.svg) ![Target: Windows](docs/assets/badge-target.svg)

[繁體中文](README.md) | English

**Network Programming — Course Final Project**

A Python TCP socket service with TLS and JSON framing, operated through a Flask web interface.

> All four types are integrated. The official release [`0.1.0_final`](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) was published on 2026-12-24. It is intended for course delivery and testing only; independent acceptance on the teacher machine and on a clean Windows machine remains pending.

[Quick start](docs/QUICKSTART.md) · [Architecture](#architecture) · [Documentation](docs/README.md) · [Releases](https://github.com/maxman2018/TCP-IP/releases)

## Release and acceptance status (2026-12-24)

`0.1.0_final` includes REL-002B-R3 security hardening. Publication, authorization and review status are separate:

- **Publication**: [`0.1.0_final`](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) has been merged into `main` and published as an official release.
- **Co-author authorization**: pending confirmation.
- **Public security review**: pending confirmation; course documents, personal data, full Git history and release assets still require review.
- **Redistribution**: public availability does not automatically grant third parties permission to redistribute, and publication does not lift existing licensing restrictions. Do not redistribute a repository mirror, full source ZIP or complete Git history without approval.

See [SECURITY.md](SECURITY.md).

## Downloads

| Edition | Purpose | Status |
| --- | --- | --- |
| Windows integration | Real TCP/TLS, SQLite; managed or external MySQL | [`0.1.0_final` official release](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) |
| Windows Preview | Isolated synthetic demonstration, no MySQL | CI packaging evidence exists; `0.1.0_final` does not include a Preview asset |
| Source | Local development and testing | Available for limited local testing |

`0.1.0_final` provides `TCPIP-Workbench-windows-x64.zip` (Windows x64 package), `receipt.json` (build and packaging receipt) and `SHA256SUMS.txt` (integrity check). MySQL Server is not bundled and the EXE is not digitally signed.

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

Download `TCPIP-Workbench-windows-x64.zip` from the [`0.1.0_final` release](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final), extract the full ZIP and run TCPIP-Workbench.exe. Managed MySQL uses a separate verified runtime and persistent local data; same-version application updates do not redownload the MySQL ZIP. External local MySQL is optional. Follow the [Windows source setup guide (Traditional Chinese)](docs/QUICKSTART.md). Do not disable TLS verification or use a root database account.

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

> The links below are historical evidence. Results apply only to the fixed revision above and are not separate tests of the release package. Some historical CI/CD acceptance evidence is retained in the original development repository and requires access to that repository. The public release can be downloaded and used without these links.

| Verification (historical evidence) | Fixed runtime revision result |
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

Types 1, 3 and 4 are based on peer-contributed backend modules; Type 2, frontend and non-chat integration are maintained by the frontend contributor. Team names, final attribution and licensing require group confirmation. Source visibility is not an open-source license. Although `0.1.0_final` has been published, co-author authorization and the public security review are still pending confirmation; publication itself does not grant third parties redistribution rights.

Local MySQL mode (introduced in LCM-001B, included in `0.1.0_final`): use the running local MySQL service without downloading vendor binaries; adopt an existing least-privilege account or explicitly create new targets, store only application credentials with user-scope Windows DPAPI. The release page records manual Windows acceptance as 10/10 PASS; compatibility with a clean Windows machine has not been independently verified.
