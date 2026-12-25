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

## USB mode

Stream over a USB cable instead of Wi-Fi. It needs `adb` (on `PATH` or in `~/Android/Sdk`) and USB debugging enabled on the phone.

```
cd receiver && uv run audiohere usb
```

Then choose **USB (adb)** under Connection in the app, enter the token (or scan the QR code) and start.

- Every attached device that has authorised the computer is set up. Use `--serial` (or `ANDROID_SERIAL`) to pick one, and stream from one phone at a time.
- The port in the app must match the receiver's port (47800, or the value of `--port`).
- Restart the command after reconnecting the cable.
- Wi-Fi clients can still connect while it runs.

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

Issues and pull requests are welcome. Keep changes focused, and run the receiver tests (`cd receiver && uv run pytest`) and the app tests (`cd app && npm test`) before submitting.

## License

Licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE). You may use, modify, and share this project for noncommercial purposes, including personal, research, and nonprofit use. Commercial use requires a separate license from the author.
