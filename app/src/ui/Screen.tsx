import type { ReactNode } from 'react';
import { ScrollView } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { makeStyles, tokens } from '../theme';

const useStyles = makeStyles((c) => ({
  safe: { flex: 1, backgroundColor: c.background },
  scroll: { flex: 1 },
  content: { padding: tokens.spacing.lg, gap: tokens.spacing.lg },
}));

export function Screen({ children }: { children?: ReactNode }) {
  const styles = useStyles();
  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
      >
        {children}
      </ScrollView>
    </SafeAreaView>
  );
}
