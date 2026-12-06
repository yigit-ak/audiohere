import React from 'react';
import {StatusBar} from 'react-native';
import {SafeAreaProvider} from 'react-native-safe-area-context';
import MainScreen from './src/screens/MainScreen';
import {ThemePrefProvider, useThemeScheme} from './src/theme';

function ThemedStatusBar() {
  const scheme = useThemeScheme();
  return (
    <StatusBar barStyle={scheme === 'dark' ? 'light-content' : 'dark-content'} />
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <ThemePrefProvider>
        <ThemedStatusBar />
        <MainScreen />
      </ThemePrefProvider>
    </SafeAreaProvider>
  );
}
