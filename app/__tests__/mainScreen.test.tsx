import React from 'react';
import {PermissionsAndroid} from 'react-native';
import {act, create, ReactTestRenderer} from 'react-test-renderer';

const mockStart = jest.fn(async (_cfg: unknown) => {});
let mockState: Record<string, unknown> | null = null;
let mockStored: string | null = null;

jest.mock('../specs/NativeAudioHereStream', () => ({
  __esModule: true,
  default: {start: (cfg: unknown) => mockStart(cfg)},
}));
jest.mock('@react-native-async-storage/async-storage', () => ({
  __esModule: true,
  default: {
    getItem: jest.fn(async () => mockStored),
    setItem: jest.fn(async (_k: string, v: string) => {
      mockStored = v;
    }),
  },
}));
jest.mock('../src/useStreamState', () => ({
  useStreamState: () => mockState,
}));
jest.mock('react-native-safe-area-context', () => ({
  SafeAreaView: ({children}: {children: React.ReactNode}) => children,
  useSafeAreaInsets: () => ({top: 0, bottom: 0, left: 0, right: 0}),
}));

import MainScreen from '../src/screens/MainScreen';
import {AppMicButton, AppSegmented, AppSwitch} from '../src/ui';

// A paired PC and switches that all differ from the defaults.
const paired = {
  host: 'studio.lan',
  port: 5123,
  token: 'QWERTY',
  voiceProcessing: false,
  source: 'mic',
};

async function render() {
  let r!: ReactTestRenderer;
  await act(async () => {
    r = create(<MainScreen />);
  });
  return r;
}

const modeSelector = (r: ReactTestRenderer) =>
  r.root
    .findAllByType(AppSegmented)
    .find(n => n.props.options.some((o: any) => o.value === 'speaker'))!;

const startButton = (r: ReactTestRenderer) => r.root.findByType(AppMicButton);

// The first render loads React Native's components, which is slow on a cold cache.
jest.setTimeout(30000);

describe('MainScreen modes', () => {
  let request: jest.SpyInstance;

  beforeEach(() => {
    mockStart.mockClear();
    mockState = null;
    mockStored = JSON.stringify(paired);
    request = jest
      .spyOn(PermissionsAndroid, 'request')
      .mockResolvedValue('granted');
  });
  afterEach(() => request.mockRestore());

  it('switches to speaker mode, remembers it and needs no microphone', async () => {
    const r = await render();
    expect(r.root.findAllByType(AppSwitch)).toHaveLength(2);

    await act(async () => modeSelector(r).props.onChange('speaker'));

    expect(r.root.findAllByType(AppSwitch)).toHaveLength(0);
    expect(startButton(r).props.accessibilityLabel).toBe('Play from PC');
    expect(JSON.parse(mockStored!)).toEqual({...paired, mode: 'speaker'});

    await act(async () => startButton(r).props.onPress());

    expect(request).not.toHaveBeenCalledWith(
      PermissionsAndroid.PERMISSIONS.RECORD_AUDIO,
    );
    expect(mockStart).toHaveBeenCalledWith({...paired, mode: 'speaker'});
    await act(async () => r.unmount());
  });

  it('asks for the microphone in mic mode', async () => {
    const r = await render();

    await act(async () => startButton(r).props.onPress());

    expect(request).toHaveBeenCalledWith(
      PermissionsAndroid.PERMISSIONS.RECORD_AUDIO,
    );
    expect(mockStart).toHaveBeenCalledWith({...paired, mode: 'mic'});
    await act(async () => r.unmount());
  });

  it('locks the selector to the mode of a running session', async () => {
    mockState = {
      state: 'streaming',
      error: null,
      rttMs: 0,
      bufMs: 0,
      lost: 0,
      late: 0,
      pcMuted: false,
      muted: false,
      level: 0,
      mode: 'speaker',
    };
    const r = await render();

    expect(modeSelector(r).props.disabled).toBe(true);
    expect(modeSelector(r).props.value).toBe('speaker');
    expect(startButton(r).props.accessibilityLabel).toBe('Playing from PC');
    await act(async () => r.unmount());
  });
});
