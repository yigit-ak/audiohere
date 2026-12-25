export const ERRORS: Record<string, string> = {
  auth: 'Auth failed: check the token',
  version: 'Protocol version mismatch',
  format: 'Audio format rejected by the PC',
  busy: 'PC is busy with another phone',
  network: 'Network error: cannot reach the PC',
  mic_unavailable: 'Microphone unavailable',
  rate_unsupported: 'Sample rate not supported',
  unsupported:
    "This PC's Audio Here receiver is too old for speaker mode. Update the receiver.",
  mode: 'Speaker mode is turned off on this PC',
};

export function errorText(code: string | null): string {
  return code ? ERRORS[code] ?? code : '';
}

// Colour role of the status dot; StatusDot maps it to a theme colour.
export type StatusTone = 'idle' | 'pending' | 'success' | 'error';

export type StatusInput = {
  state: 'idle' | 'connecting' | 'streaming' | 'reconnecting' | 'error';
  error: string | null;
  muted: boolean;
  pcMuted: boolean;
  mode: 'mic' | 'speaker';
};

export function statusView(
  st: StatusInput | null,
): {tone: StatusTone; label: string} {
  let tone: StatusTone = 'idle';
  let label = 'Stopped';
  if (st) {
    switch (st.state) {
      case 'connecting':
        tone = 'pending';
        label = 'Connecting to PC...';
        break;
      case 'streaming':
        if (st.error === 'mic_unavailable') {
          tone = 'error';
          label = 'Mic unavailable';
        } else {
          tone = 'success';
          label = st.mode === 'speaker' ? 'Playing from PC' : 'Streaming';
        }
        break;
      case 'reconnecting':
        tone = 'pending';
        label = 'Reconnecting...';
        break;
      case 'error':
        tone = 'error';
        label = errorText(st.error) || 'Error';
        break;
    }
    if (st.muted || st.pcMuted) {
      label += ' - Muted';
    }
  }
  return {tone, label};
}
