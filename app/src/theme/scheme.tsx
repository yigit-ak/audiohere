// Adapted from todoapp `mobile/theme/scheme.tsx`. Only this folder reads the system scheme (DS-11).
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import {
  StyleSheet,
  useColorScheme,
  type ImageStyle,
  type TextStyle,
  type ViewStyle,
} from 'react-native';

import { loadThemePref, saveThemePref, type ThemePref } from '../themePrefs';
import { themeColors, type ColorScheme, type ThemeColors } from './tokens';

const SchemeContext = createContext<ColorScheme>('light');

export function ThemeSchemeProvider({
  scheme,
  children,
}: {
  scheme: ColorScheme;
  children: ReactNode;
}) {
  return <SchemeContext.Provider value={scheme}>{children}</SchemeContext.Provider>;
}

// Follows the phone's system setting (null -> 'light'); no manual toggle.
export function SystemThemeProvider({ children }: { children: ReactNode }) {
  const system = useColorScheme();
  return <ThemeSchemeProvider scheme={system === 'dark' ? 'dark' : 'light'}>{children}</ThemeSchemeProvider>;
}

const PrefContext = createContext<{ pref: ThemePref; setPref: (p: ThemePref) => void }>({
  pref: 'system',
  setPref: () => {},
});

// The stored preference (System / Light / Dark) resolved against the phone's setting.
export function ThemePrefProvider({ children }: { children: ReactNode }) {
  const system = useColorScheme();
  const [pref, setPrefState] = useState<ThemePref>('system');
  useEffect(() => {
    loadThemePref().then(setPrefState);
  }, []);
  const setPref = (p: ThemePref) => {
    setPrefState(p);
    saveThemePref(p).catch(() => {});
  };
  const scheme: ColorScheme = pref === 'system' ? (system === 'dark' ? 'dark' : 'light') : pref;
  return (
    <PrefContext.Provider value={{ pref, setPref }}>
      <ThemeSchemeProvider scheme={scheme}>{children}</ThemeSchemeProvider>
    </PrefContext.Provider>
  );
}

export function useThemePref() {
  return useContext(PrefContext);
}

export function useThemeScheme(): ColorScheme {
  return useContext(SchemeContext);
}

// For colour props read in render (ActivityIndicator, StatusBar). Styles go through makeStyles.
export function useColors(): ThemeColors {
  return themeColors[useThemeScheme()];
}

type NamedStyles = Record<string, ViewStyle | TextStyle | ImageStyle>;

// Builds the light and the dark sheet once, at module load; the returned hook picks the active one.
export function makeStyles<T extends NamedStyles>(factory: (c: ThemeColors) => T): () => T {
  const sheets: Record<ColorScheme, T> = {
    light: StyleSheet.create(factory(themeColors.light)),
    dark: StyleSheet.create(factory(themeColors.dark)),
  };
  return () => sheets[useThemeScheme()];
}
