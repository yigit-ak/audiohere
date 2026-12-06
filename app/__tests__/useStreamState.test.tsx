import React from 'react';
import {act, create} from 'react-test-renderer';

const mockGetState = jest.fn();
jest.mock('../specs/NativeAudioHereStream', () => ({
  __esModule: true,
  default: {getState: (...a: unknown[]) => mockGetState(...a)},
}));

import {AppState} from 'react-native';
import {useStreamState} from '../src/useStreamState';

function Probe() {
  useStreamState();
  return null;
}

const mk = (state: string) => ({
  state,
  error: null,
  rttMs: 0,
  bufMs: 0,
  lost: 0,
  late: 0,
  pcMuted: false,
  muted: false,
  level: 0,
});

async function advance(ms: number) {
  await act(async () => {
    jest.advanceTimersByTime(ms);
  });
}

describe('useStreamState', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    mockGetState.mockReset();
    (AppState as {currentState: string}).currentState = 'active';
  });
  afterEach(() => {
    jest.useRealTimers();
    jest.restoreAllMocks();
  });

  it('polls every 500 ms when idle and every 100 ms when streaming', async () => {
    let current = 'idle';
    mockGetState.mockImplementation(() => Promise.resolve(mk(current)));
    let r: ReturnType<typeof create>;
    await act(async () => {
      r = create(<Probe />);
    });
    mockGetState.mockClear();

    await advance(1000);
    expect(mockGetState).toHaveBeenCalledTimes(2);

    current = 'streaming';
    await advance(500); // poll sees streaming, interval switches
    mockGetState.mockClear();
    await advance(1000);
    expect(mockGetState).toHaveBeenCalledTimes(10);

    current = 'idle';
    await advance(100);
    mockGetState.mockClear();
    await advance(1000);
    expect(mockGetState).toHaveBeenCalledTimes(2);

    await act(async () => {
      r!.unmount();
    });
  });
});
