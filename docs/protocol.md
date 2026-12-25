# Shared contracts (Audio Here)

Keep this file in sync with `.claude/plans/audiohere/contracts.md`. Protocol version is `1`.

Shared MAC test vector: token `A` repeated 26 times, nonce 16 zero bytes, gives
`dfd09e76cf227d033f7fddc1ea02e3aefb99c2809c31f82640eb859d93ee24e5`.

## Ports and defaults
- TCP control 47800, UDP audio 47801, both bound on the receiver at `0.0.0.0`.
- Audio: `s16le`, 48000 Hz, 1 channel, frame = 10 ms = 480 samples = 960 bytes.
- Token: 16 random bytes, base32 without padding (26 chars). Stored at
  `~/.config/audiohere/token` with mode 0600, created on first run. `audiohere --new-token` replaces it.

## Control channel (TCP, UTF-8 JSON, one object per `\n`-terminated line, max 4 KiB)
1. Server, as soon as the client connects: `{"t":"challenge","v":1,"nonce":"<32 hex>"}`
2. Client: `{"t":"hello","v":1,"device":"<model>","mac":"<64 hex>","rate":48000,"ch":1,"fmt":"s16le","frame_ms":10}`
   where `mac = hex(HMAC-SHA256(key=token_ascii_bytes, msg=bytes.fromhex(nonce)))`.
   The token is trimmed and uppercased first.
3. Server replies with one of:
   - `{"t":"welcome","session":<u32>,"udp_port":47801,"jitter_ms":30}`
   - `{"t":"error","code":"auth"|"version"|"format"|"busy","msg":"..."}`, then closes.
   The server uses `hmac.compare_digest`. The client has 5 s to send hello.
4. Heartbeat: the client sends `{"t":"ping","ts":<ms>}` every 1 s. The server replies
   `{"t":"pong","ts":<echo>,"buf_ms":<int>,"lost":<u32>,"late":<u32>}`. If no ping arrives
   for 3 s the server ends the session. If no pong arrives for 3 s the client reconnects.
5. Either side may send `{"t":"bye"}` before closing.
6. Client mute: `{"t":"mute","on":bool}` (client to server). While on, packets carry flag bit0 and no payload.
7. PC mute (tray): `{"t":"pc_mute","on":bool}` (server to client). The server writes silence
   while it is on. The client only displays it.
- Only one session is allowed at a time. A second hello gets `busy`. From S5, a new hello
  from the same IP replaces the old session.
- Unknown `t` values are ignored.

## Audio over the control channel (USB)
`adb reverse` forwards TCP only, so a client on USB sends audio on the control connection.
- `hello` may carry `"audio":"tcp"`. `welcome` then has `"udp_port":0`. A receiver that does not know the field
  answers with its UDP port, and the client reports a `version` error.
- After `welcome`, the client may send binary frames between JSON lines: byte `0x00`, a u16 length (big-endian),
  then one audio packet (the format below). JSON lines start with `{`, so the first byte tells them apart.
- Both ends set `TCP_NODELAY`.

## Audio packet (UDP to the server's udp_port, big-endian)
| Offset | Size | Field |
|---|---|---|
| 0 | 2 | magic `0x504D` ("PM") |
| 2 | 1 | version `1` |
| 3 | 1 | flags: bit0 = muted (payload empty), other bits 0 |
| 4 | 4 | session (u32) |
| 8 | 4 | seq (u32, starts at 0, +1 per frame, wraps) |
| 12 | 960 | PCM payload (absent when muted) |

The server accepts a packet only if magic, version and session match and the source IP
equals the TCP peer IP. Anything else is dropped silently.

## Jitter buffer rules (receiver)
- Playout starts once 3 frames are buffered. One frame is played per write slot.
- A missing seq gets silence and counts as `lost`. A frame arriving after its slot is dropped and counts as `late`.
- If depth exceeds 12 frames, the oldest are dropped. If the 2 s average depth is above
  target + 2 frames, one frame is dropped. If the buffer runs empty, playout re-primes.
- Seq comparison uses u32 serial arithmetic.

## Virtual source (receiver)
Primary method:
```
pactl load-module module-pipe-source source_name=audiohere_mic \
  file=$XDG_RUNTIME_DIR/audiohere.fifo format=s16le rate=48000 channels=1 \
  source_properties=device.description="Audio Here Mic"
```
- stdout is the module id. Unload it with `pactl unload-module <id>` on exit.
- At startup, unload any module listed by `pactl -f json list modules` whose argument
  contains `source_name=audiohere_mic`.
- Open the FIFO O_WRONLY and run `fcntl(fd, F_SETPIPE_SZ, 4096)`. The blocking write acts as the playout clock.

Fallback (`--backend loopback`):
```
pw-loopback -n audiohere \
  --capture-props='media.class=Audio/Sink node.name=audiohere_mic_sink audio.channels=1' \
  --playback-props='media.class=Audio/Source node.name=audiohere_mic node.description="Audio Here Mic" audio.channels=1'
pw-cat --playback --target audiohere_mic_sink --rate 48000 --channels 1 --format s16 --latency 20ms -
```

## Pairing URI (used from S5)
`audiohere://<host>:<tcp_port>?token=<TOKEN>&v=1`, where host is the PC's primary LAN IPv4.
mDNS service type: `_audiohere._tcp`, port 47800, TXT `v=1`.

## Turbo Module API (`app/specs/NativeAudioHereStream.ts`, codegen name `NativeAudioHereStream`)
```ts
export interface Spec extends TurboModule {
  start(cfg: { host: string; port: number; token: string; source: 'mic' | 'tone';
               voiceProcessing: boolean;
               transport?: string /* 'udp' (default) | 'tcp' */ }): Promise<void>;   // starts StreamService
  stop(): Promise<void>;
  setMute(on: boolean): void;
  getState(): Promise<{ state: 'idle'|'connecting'|'streaming'|'reconnecting'|'error';
    error: string | null; rttMs: number; bufMs: number; lost: number; late: number;
    pcMuted: boolean; muted: boolean;
    level: number /* 0..1, peak over the last 100 ms */ }>;
  scanQr(): Promise<string | null>;                           // S5, returns the pairing URI
  discover(timeoutMs: number): Promise<Array<{ name: string; host: string; port: number }>>; // S5
}
export default TurboModuleRegistry.getEnforcing<Spec>('NativeAudioHereStream');
```
JS polls `getState()` every 100 ms while streaming, otherwise 500 ms, while the screen is visible. There are no event emitters,
which keeps codegen simple. S3 may stub `scanQr`/`discover` so they reject with "not implemented".
`error` strings: `auth`, `version`, `format`, `busy`, `network`, `mic_unavailable`, `rate_unsupported`.

## Firewall (the user runs this once, documented in README)
`sudo firewall-cmd --permanent --add-port=47800/tcp --add-port=47801/udp && sudo firewall-cmd --reload`
For mDNS: `sudo firewall-cmd --permanent --add-service=mdns && sudo firewall-cmd --reload`

