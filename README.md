[English](README.md) | [简体中文](README.zh-CN.md)

<div align="center">

<img src="./docs/images/app-icon.png" width="100" alt="GPT Mini personal patches icon" />

# GPT Mini Personal Patches — Public Edition

</div>

A reversible modification layer for **CoimgRain's desktop Codex Mini / GPT Mini 5.11.1 (v5.11.1a)**. It preserves upstream accounts, membership, authorization, connections, and chat behavior. Additions include project-path normalization, fair grouped pagination, a two-pane layout for foldable/wide screens, and optional routes supplied by the user.

This is patch source and tooling, **not a complete GPT Mini installer**. It follows the upstream non-commercial source license. It is not MIT or an open-source project with unrestricted commercial use. Read [LICENSE](LICENSE) and the [upstream notes](UPSTREAM.md) first.

## Download and first use

1. Install and configure GPT Mini yourself from the [official CoimgRain/Codex-Mini release](https://github.com/CoimgRain/Codex-Mini/releases/tag/codex-mini-v5.11.1). Follow upstream account and authorization procedures.
2. Download the patch ZIP from [this repository's Releases](https://github.com/Alervery/gpt-mini-personal-patches/releases/latest), check `SHA256SUMS`, and extract it into a separate directory. You need Python 3.10+ and Node.js. Local Node syntax checks were used for this release.
3. Close the GPT Mini instance you plan to modify. Run the read-only check and isolated build from the patch directory. `--root` is your own installation directory, not the patch directory.

```powershell
$miniRoot = Join-Path $env:LOCALAPPDATA 'Programs/GPT Mini'
python patch.py check --root $miniRoot
python patch.py build --root $miniRoot
```

After checks pass, install into that directory with `apply`:

```powershell
python patch.py apply --root $miniRoot
```

The output gives a snapshot directory. **Keep it**: it restores your own original files and must not be uploaded. Reopen GPT Mini, authorize through the normal upstream flow, and open `/codex/foldable-ui` on the same service using your own authorization. The patch does not sign in for you or provide the author's service or account.

At 600×480 CSS pixels or larger, the foldable/wide-screen UI shows resizable project panes with a reset to equal halves. Narrow screens return to the original overlay layout. Physical hinges, different Android WebViews, and remote-account flows were not reverified for this release.

## Optional: configure your own three routes

Route configuration is empty by default. If you manage your own Mini service endpoints, copy `routes.example.json` to a private directory. Set `baseUrl` and `enabled:true` for the `local`, `relay`, or `ipv6` routes you need. Set `GPT_MINI_PUBLIC_ROUTES_FILE` in the **GPT Mini server process** to the path of that file.

Endpoints must be services you control that can validate the same authorization. The IPv6 field accepts HTTPS only. The example contains no DDNS, certificate, address, token, or port-forwarding configuration. The patch does not start a proxy, change the firewall, request a certificate, or treat a configured address as proof of connectivity.

With `?transport=ipv6`, page requests stay on the current HTTPS origin and silent relay fallback is rejected. This mode is off by default. Route switching reuses current authorization, so never enter an untrusted third-party endpoint. The public edition has no preset author computer or private server.

## Upgrades, rollback, and removal

The tool refuses unknown versions, changed anchor counts, or existing private deployment integrations. Wait for an adapted patch. Do not change version metadata to force a pass, or replace a new `server.js` with an old complete copy.

To roll back, exit GPT Mini and use the snapshot path printed by `apply`. Replace `<SNAPSHOT_DIRECTORY>` below with that actual path:

```powershell
python patch.py rollback --root $miniRoot --snapshot <SNAPSHOT_DIRECTORY>
```

The tool checks current file hashes. If an upstream upgrade or another patch changed those files, it refuses to overwrite them. Restart GPT Mini after restoration. You may then remove the patch directory. The tool never copies or clears private settings or real chats. Keep any snapshot you may still need.

## Differences from upstream and the private edition

| Upstream/private capability | This public patch |
| --- | --- |
| Upstream chat, login, authorization, membership, models, connections | Reused rather than replaced with a new implementation |
| Project list | Normalizes Windows path case/slashes; interleaves projects during pagination, with pinned items first |
| Mobile chat overlay | Adds wide-screen panes, a draggable divider, and narrow-screen fallback |
| Personal home-network integration | User-supplied endpoints; no author server, DDNS, certificates, or startup watchdog |
| Private launchers, notifications, Android signing customizations | Not distributed; obtain upstream Android packages yourself |
| Upgrade maintenance | Targets 5.11.1a only; build/check before applying; hash-protected rollback |

This is the independently reusable public subset of a private modification. It does not claim every private remote-control, notification, or native Android feature. Alervery's changes are distinguished from upstream behavior; development used AI assistance. [CHANGELOG](CHANGELOG.md) records this release.

## Verification and limits

```powershell
python -m unittest -v test_patch.py
```

Eight tests passed. An isolated copy of real 5.11.1a files also completed `check → build → apply → rollback`; restored hashes matched and the live installation was unchanged. JS syntax checks passed. Release verification did not read real chats or credentials, or start the user's remote sessions. These results do not verify every upstream feature or a physical foldable device. See the [verification record](docs/VERIFICATION.md).

No new signed-in runtime screenshot is provided, to avoid reusing private sessions. Source layout assets and generated output are available for your own checks. Redacted real screenshots can be added later.

## Upstream and license

The upstream author is **CoimgRain**, project [Codex-Mini](https://github.com/CoimgRain/Codex-Mini). The original **Codex Mini Source-Available Non-Commercial License 1.0** is preserved unchanged. Commercial use requires written permission under its terms. This repository grants no additional commercial or trademark rights. It distributes only the modification layer and does not present the full upstream work as original or official.
