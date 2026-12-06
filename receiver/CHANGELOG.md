# Changelog

All notable changes to the receiver are recorded here. Versions follow [Semantic Versioning](https://semver.org/); while the major version is `0`, minor versions may include breaking changes.

## [0.1.0] - 2026-12-06

First release.

- Receives the phone's microphone stream over the LAN (TCP control, UDP audio) and plays it into a PipeWire virtual input device.
- Pairing by QR code, with a token that must match on each connection.
- System tray status and pairing dialog.
- Protocol version `1` (see `docs/protocol.md`).

Not yet verified end to end on a real device.
