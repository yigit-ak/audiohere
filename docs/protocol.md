# Shared contracts (Audio Here)

Protocol version is `1`.

Shared MAC test vector: token `A` repeated 26 times, nonce 16 zero bytes, gives
`dfd09e76cf227d033f7fddc1ea02e3aefb99c2809c31f82640eb859d93ee24e5`.

## Ports and defaults
- TCP control 47800, UDP audio 47801, both bound on the receiver at `0.0.0.0`.
- Audio: `s16le`, 48000 Hz, 1 channel, frame = 10 ms = 480 samples = 960 bytes.
- Token: 16 random bytes, base32 without padding (26 chars). Stored at
  `~/.config/audiohere/token` with mode 0600, created on first run. `audiohere --new-token` replaces it.

## Control channel (TCP, UTF-8 JSON, one object per `\n`-terminated line, max 4 KiB)
1. Server, as soon as the client connects: `{"t":"challenge","v":1,"nonce":"<32 hex>"}`
2. Client: `{"t":"hello","v":1,"device":"<model>","mac":"<64 hex>","rate":48000,"ch":1,"fmt":"s16le","frame_ms":10,"mode":"mic"|"speaker"}`
   where `mac = hex(HMAC-SHA256(key=token_ascii_bytes, msg=bytes.fromhex(nonce)))`.
   The token is trimmed and uppercased first. `mode` is optional; a missing `mode` means `mic`
   (today's behaviour: phone microphone to PC). See "Speaker mode" below for `mode: "speaker"`
   (PC audio to phone).
3. Server replies with one of:
   - `{"t":"welcome","session":<u32>,"udp_port":47801,"jitter_ms":30,"mode":"mic"|"speaker"}`,
     echoing the accepted mode.
   - `{"t":"error","code":"auth"|"version"|"format"|"busy"|"mode","msg":"..."}`, then closes.
     `mode` means an unknown mode value, or `speaker` requested while the receiver has no virtual
     sink (started with `--no-speaker`, or the sink failed to open).
   The server uses `hmac.compare_digest`. The client has 5 s to send hello.
4. Heartbeat: the client sends `{"t":"ping","ts":<ms>}` every 1 s. In mic mode this carries no
   other fields; in speaker mode it also carries the phone's playout stats:
   `{"t":"ping","ts":<ms>,"buf_ms":<int>,"lost":<u32>,"late":<u32>}`. The server replies
   `{"t":"pong","ts":<echo>,"buf_ms":<int>,"lost":<u32>,"late":<u32>}` (in speaker mode these are
   always 0; the phone ignores them). If no ping arrives for 3 s the server ends the session. If
   no pong arrives for 3 s the client reconnects.
5. Either side may send `{"t":"bye"}` before closing.
6. Client mute: `{"t":"mute","on":bool}` (client to server). In mic mode, while on, packets carry
   flag bit0 and no payload. In speaker mode it means "phone muted locally"; the receiver keeps
   sending audio (so unmuting is instant) and just shows the mute in the tray.
7. PC mute (tray): `{"t":"pc_mute","on":bool}` (server to client). In mic mode the server writes
   silence while it is on. In speaker mode the receiver sends muted packets (flag bit0, no
   payload) while it is on. Either way the client only displays it.
- Only one session is allowed at a time. A second hello gets `busy`. From S5, a new hello
  from the same IP replaces the old session.
- Unknown `t` values are ignored.

## Audio packet (UDP to the server's udp_port, big-endian)
| Offset | Size | Field |
|---|---|---|
| 0 | 2 | magic `0x504D` ("PM") |
| 2 | 1 | version `1` |
| 3 | 1 | flags: bit0 = muted (payload empty), bit1 = probe (speaker mode only, payload empty), other bits 0 |
| 4 | 4 | session (u32) |
| 8 | 4 | seq (u32, starts at 0, +1 per frame, wraps) |
| 12 | 960 | PCM payload (absent when muted or a probe) |

The server accepts a packet only if magic, version and session match and the source IP
equals the TCP peer IP. Anything else is dropped silently. In mic mode the server ignores
probes; in speaker mode it ignores audio packets from the phone (see "Speaker mode" below).

## Speaker mode
Speaker mode streams PC audio to the phone, the reverse direction of the default mic mode.
The receiver captures its default audio output through a virtual sink
(`sink_name=audiohere_speaker`, description `Audio Here Speaker`, monitor source
`audiohere_speaker.monitor`) and streams it to the phone over the same UDP port.
While a speaker session is active, the receiver makes that sink the default output. Afterwards it
restores the previous default, if that sink still exists.

- A receiver started with `--no-speaker`, or whose virtual sink failed to open, rejects a
  `mode: "speaker"` hello with `{"t":"error","code":"mode",...}`.
- Phone to PC, probe: flags = bit1 (`FLAG_PROBE`), seq = 0, no payload. The phone sends 3 probes
  right after `welcome`, 20 ms apart, then 1 per second, all from the same socket that receives
  audio, so the receiver knows where to send audio and the phone may rebind.
- PC to phone, audio: flags 0 with a 960-byte payload, or flags bit0 with no payload (muted).
  `seq` starts at 0 and goes up by 1 per 10 ms frame, wrapping at 2^32.
- The receiver accepts a probe only if magic, version and session match and the source IP equals
  the TCP peer IP. It sets its target address to the probe's source `(ip, port)` and updates it on
  every valid probe.
- The receiver sends audio only while a speaker session is active and it has seen at least one
  probe, always from its bound UDP port.
- The phone accepts a packet only if it comes from the receiver's IP and `udp_port`, and the
  magic, version and session match. The phone's socket is `connect()`ed to that address.
- The phone's jitter buffer follows the same rules as "Jitter buffer rules (receiver)" below,
  except: target 5 frames (50 ms), max depth 20, plus drift handling (a later step).
- New app error string: `unsupported` — sent when the receiver's `welcome` has no `mode` field
  (an old receiver that predates this feature). The app sends `bye`, closes, and shows this error
  without reconnecting.
- Compatibility (why this does not bump the protocol version):

  | App | Receiver | Result |
  |---|---|---|
  | old | new | No `mode` in hello, so mic mode as today. |
  | new, mic | old | Unchanged. |
  | new, speaker | old | The old receiver accepts the hello but its `welcome` has no `mode`. The app sends `bye`, closes and shows error `unsupported`. It does not reconnect. |
  | new, speaker | new | Speaker session. |
- Optional: the mDNS TXT record gains `modes=mic,speaker` when the receiver's virtual sink is open
  (`modes=mic` otherwise). The QR pairing URI is unchanged.
- No firewall change: the phone's probes reach the already-open udp/47801, and the PC's audio
  goes back to the phone's ephemeral port as outgoing traffic.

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
               voiceProcessing: boolean }): Promise<void>;   // starts StreamService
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
`error` strings: `auth`, `version`, `format`, `busy`, `mode`, `unsupported`, `network`, `mic_unavailable`, `rate_unsupported`.

## Firewall (the user runs this once, documented in README)
`sudo firewall-cmd --permanent --add-port=47800/tcp --add-port=47801/udp && sudo firewall-cmd --reload`
For mDNS: `sudo firewall-cmd --permanent --add-service=mdns && sudo firewall-cmd --reload`

