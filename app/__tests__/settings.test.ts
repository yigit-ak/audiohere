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

import {DEFAULT_SETTINGS, loadSettings, saveSettings} from '../src/settings';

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
  };
  await saveSettings(s);
  expect(await loadSettings()).toEqual(s);
});
