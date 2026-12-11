# Changelog

All notable changes to the receiver are recorded here. Versions follow [Semantic Versioning](https://semver.org/); while the major version is `0`, minor versions may include breaking changes.

## [Unreleased]

- Added a local control API (`audiohere.control`): a Unix domain socket, newline-delimited JSON, for a desktop UI running in its own process to drive the receiver. Supports `get_state`, `set_pc_mute`, `stop`, and `get_pairing_info`, and pushes a state update on connect and on every change. Enabled automatically by `serve`, with a path overridable via `--control-socket`. This is a separate, local-only channel; it does not affect the phone wire protocol.

## [0.1.0] - 2026-12-06

First release.

- Receives the phone's microphone stream over the LAN (TCP control, UDP audio) and plays it into a PipeWire virtual input device.
- Pairing by QR code, with a token that must match on each connection.
- System tray status and pairing dialog.
- Protocol version `1` (see `docs/protocol.md`).

Not yet verified end to end on a real device.
