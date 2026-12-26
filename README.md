# Audio Here

Use an Android phone as a wireless microphone for a Linux PC (KDE Wayland, PipeWire). The phone captures audio and streams it over the LAN (TCP control, UDP audio); a Python receiver on the PC plays it into a virtual microphone source named "Audio Here".

> **Work in progress.** The project is not yet tested end to end on a real device. See [Status](#status).

## Requirements

- PC: Linux with KDE Wayland and PipeWire, Python 3.12+ and [uv](https://docs.astral.sh/uv/).
- Phone: Android 8.0 (API 26) or newer, on the same LAN as the PC.
- Node.js and the Android SDK for building the app.

## Layout

- `receiver/` Python receiver (`audiohere` CLI, virtual source, tray).
- `app/` React Native Android app with a native streaming module.
- `docs/protocol.md` wire protocol and module API.
- `.claude/plans/` implementation plans.

## Quick start

Receiver:

```
cd receiver && uv run audiohere serve
```

App:

```
cd app && npm i && npx react-native run-android
```

App details:

- React Native 0.88.1, minimum Android SDK 26.
- Package id: `dev.audiohere`.
- Not yet verified on a device: the test tone and the real mic.
- Release builds need an upload keystore. Set `MYAPP_UPLOAD_STORE_FILE`, `MYAPP_UPLOAD_STORE_PASSWORD`, `MYAPP_UPLOAD_KEY_ALIAS` and `MYAPP_UPLOAD_KEY_PASSWORD` in `~/.gradle/gradle.properties`. Without them, release builds are not signed.

## Firewall

Run once on the PC:

```
sudo firewall-cmd --permanent --add-port=47800/tcp --add-port=47801/udp && sudo firewall-cmd --reload
```

For mDNS discovery:

```
sudo firewall-cmd --permanent --add-service=mdns && sudo firewall-cmd --reload
```

## Protocol

See [docs/protocol.md](docs/protocol.md).

## Contributing

Issues and pull requests are welcome. Keep changes focused. CI runs the following on every pull request, so run them before submitting.

App lint and JavaScript tests:

```
cd app
npm ci
npm run lint
npm test
```

App native tests (needs JDK 17 and the Android SDK; run `npm ci` first):

```
cd app/android
./gradlew :app:testDebugUnitTest
```

Receiver tests:

```
cd receiver
uv sync --locked --all-extras
uv run --no-sync pytest
```

## License

Licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE). You may use, modify, and share this project for noncommercial purposes, including personal, research, and nonprofit use. Commercial use requires a separate license from the author.
