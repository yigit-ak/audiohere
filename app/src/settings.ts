import AsyncStorage from '@react-native-async-storage/async-storage';

export type Settings = {
  host: string;
  port: number;
  token: string;
  voiceProcessing: boolean;
  source: 'mic' | 'tone';
  // 'mic' sends the phone's microphone to the PC; 'speaker' plays the PC's audio.
  mode: 'mic' | 'speaker';
};

export const DEFAULT_SETTINGS: Settings = {
  host: '',
  port: 47800,
  token: '',
  voiceProcessing: true,
  source: 'mic',
  mode: 'mic',
};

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
