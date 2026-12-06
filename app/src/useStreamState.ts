import {useEffect, useState} from 'react';
import {AppState} from 'react-native';
import NativeAudioHereStream from '../specs/NativeAudioHereStream';

export type StreamStateInfo = Awaited<
  ReturnType<typeof NativeAudioHereStream.getState>
>;

export const STREAMING_POLL_MS = 100;
export const IDLE_POLL_MS = 500;

export function useStreamState(): StreamStateInfo | null {
  const [state, setState] = useState<StreamStateInfo | null>(null);
  const streaming = state?.state === 'streaming';
  const intervalMs = streaming ? STREAMING_POLL_MS : IDLE_POLL_MS;

  useEffect(() => {
    let timer: ReturnType<typeof setInterval> | null = null;
    let alive = true;
    const poll = () => {
      NativeAudioHereStream.getState()
        .then(s => alive && setState(s))
        .catch(() => {});
    };
    const begin = () => {
      if (!timer) {
        poll();
        timer = setInterval(poll, intervalMs);
      }
    };
    const end = () => {
      if (timer) {
        clearInterval(timer);
        timer = null;
      }
    };
    if (AppState.currentState === 'active') {
      begin();
    }
    const sub = AppState.addEventListener('change', s =>
      s === 'active' ? begin() : end(),
    );
    return () => {
      alive = false;
      end();
      sub.remove();
    };
  }, [intervalMs]);

  return state;
}
