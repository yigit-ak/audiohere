import AsyncStorage from '@react-native-async-storage/async-storage';

export type Settings = {
  host: string;
  port: number;
  token: string;
  voiceProcessing: boolean;
  source: 'mic' | 'tone';
  connection: 'wifi' | 'usb';
};

export const DEFAULT_SETTINGS: Settings = {
  host: '',
  port: 47800,
  token: '',
  voiceProcessing: true,
  source: 'mic',
  connection: 'wifi',
};

/** Where to connect. USB reaches the PC through `adb reverse` on the phone's own loopback. */
export function streamTarget(s: Settings) {
  return s.connection === 'usb'
    ? {host: '127.0.0.1', port: s.port, transport: 'tcp'}
    : {host: s.host.trim(), port: s.port, transport: 'udp'};
}

const KEY = 'audiohere.settings';

export async function loadSettings(): Promise<Settings> {
  try {
    const raw = await AsyncStorage.getItem(KEY);
    if (!raw) {
      return {...DEFAULT_SETTINGS};
    }
    return {...DEFAULT_SETTINGS, ...JSON.parse(raw)};
  } catch {
    return {...DEFAULT_SETTINGS};
  }
}

export async function saveSettings(s: Settings): Promise<void> {
  await AsyncStorage.setItem(KEY, JSON.stringify(s));
}
