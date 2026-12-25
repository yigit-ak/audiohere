jest.mock('@react-native-async-storage/async-storage', () => {
  const store: Record<string, string> = {};
  return {
    __esModule: true,
    default: {
      getItem: jest.fn(async (k: string) => store[k] ?? null),
      setItem: jest.fn(async (k: string, v: string) => {
        store[k] = v;
      }),
    },
  };
});

import {
  DEFAULT_SETTINGS,
  loadSettings,
  saveSettings,
  streamTarget,
} from '../src/settings';

test('defaults', async () => {
  expect(await loadSettings()).toEqual(DEFAULT_SETTINGS);
  expect(DEFAULT_SETTINGS.port).toBe(47800);
  expect(DEFAULT_SETTINGS.voiceProcessing).toBe(true);
});

test('round trip', async () => {
  const s = {
    host: '192.168.1.5',
    port: 47800,
    token: 'ABC',
    voiceProcessing: false,
    source: 'tone' as const,
    connection: 'usb' as const,
  };
  await saveSettings(s);
  expect(await loadSettings()).toEqual(s);
});

test('USB goes to loopback over TCP and keeps the chosen port', () => {
  const s = {...DEFAULT_SETTINGS, host: ' desk-pc.lan ', port: 5123};
  expect(streamTarget(s)).toEqual({
    host: 'desk-pc.lan',
    port: 5123,
    transport: 'udp',
  });
  expect(streamTarget({...s, connection: 'usb'})).toEqual({
    host: '127.0.0.1',
    port: 5123,
    transport: 'tcp',
  });
});
