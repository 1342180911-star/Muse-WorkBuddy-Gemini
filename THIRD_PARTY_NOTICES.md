# Third-Party Notices & Attribution

`Muse-WorkBuddy-Gemini` itself is released under the MIT No Claude License (MIT plus an
additional restriction on Anthropic, PBC and its affiliates/subsidiaries; see `LICENSE`). It integrates with or
draws architectural inspiration from the following external projects. No third-party
source code is vendored into this repository unless explicitly stated.

## 1. gemini-desktop-bridge

- **Role in this architecture**: Local UI Automation relay on an isolated Windows
  desktop for driving Gemini Desktop (including Task mode with repository import).
- **Upstream References**:
  - Windows isolated-desktop UI Automation bridge:
    [Uderwood-TZ/gemini-desktop-bridge](https://github.com/Uderwood-TZ/gemini-desktop-bridge).
  - macOS Accessibility MCP bridge (MIT License): `LckAndLove/gemini-desktop-bridge`.
- **License Verification (2026-12-29)**:
  - **Conclusion: MIT License** (`SPDX: MIT`), Copyright (c) 2026 Gemini Desktop Bridge
    contributors.
  - Verified against both the upstream GitHub repository metadata / `LICENSE` on
    branch `main` and a local clone of `Uderwood-TZ/gemini-desktop-bridge`; the
    upstream README also declares MIT in its license badge and License section.
  - MIT is permissive: use, copy, modify, merge, publish, distribute, sublicense,
    and sell are permitted provided that the upstream copyright notice and permission
    notice are included in all copies or substantial portions of the software.
    The upstream software is provided "AS IS", without warranty.
- **Integration Boundary & Risk**:
  - `Muse-WorkBuddy-Gemini` does **not** vendor, copy, or modify any
    `gemini-desktop-bridge` source files; it only documents the local bridge
    interface and lets users point `config.local.json` to their own installed CLI
    or HTTP/MCP endpoint. Because no upstream code is bundled, no upstream LICENSE
    file needs to be shipped with this repository for the current release.
  - If a future release chooses to bundle upstream files or distribute derivative
    works of the bridge, the upstream MIT copyright and permission notice must be
    reproduced verbatim (e.g. include its `LICENSE` and extend the attribution
    below) before publishing.
  - Attribution to the upstream authors is requested as good practice even for
    reference-only integration. Gemini Desktop, Muse, and WorkBuddy are separate
    third-party products with their own terms of service, which are not covered by
    this license or the upstream MIT license.

## 2. WorkBuddy CDP Automation Technique (`dsh-wb` Audit)

- **Upstream Reference**: `YE-ZINAN/dsh-wb` (MIT License) — connects a harness to
  WorkBuddy via local Chrome DevTools Protocol (CDP) GUI driving.
- **Audit Conclusion Applied**:
  - WorkBuddy is Electron-based and exposes standard DevTools targets when launched
    with `--remote-debugging-address=127.0.0.1 --remote-debugging-port=<port>`.
  - `src/wb_cdp_client.py` is an independent, minimal Python CDP client written
    from scratch for `Muse-WorkBuddy-Gemini`, applying the audited localhost-only CDP
    target discovery and DOM input/observation pattern.
- **Original License**: MIT License (Copyright belongs to `YE-ZINAN` and
  contributors of `dsh-wb`).
