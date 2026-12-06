import AsyncStorage from '@react-native-async-storage/async-storage';

// The theme preference (todoapp DS-12: System / Light / Dark), device-local.
export type ThemePref = 'system' | 'light' | 'dark';

const KEY = 'themePref';

export const THEME_PREFS: ThemePref[] = ['system', 'light', 'dark'];

export async function loadThemePref(): Promise<ThemePref> {
  try {
    const raw = await AsyncStorage.getItem(KEY);
    return raw === 'light' || raw === 'dark' ? raw : 'system';
  } catch {
    return 'system';
  }
}

export async function saveThemePref(pref: ThemePref): Promise<void> {
  await AsyncStorage.setItem(KEY, pref);
}
