import type { ReactNode } from 'react';
import { View } from 'react-native';

import { makeStyles, tokens } from '../theme';
import { AppText } from './AppText';

type Props = { title: string; subtitle?: string; trailing?: ReactNode };

const useStyles = makeStyles(() => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: tokens.shell.pageHeaderPaddingVertical,
    gap: tokens.shell.pageHeaderGap,
  },
  text: { flex: 1 },
}));

// The top of a page: title, muted subtitle and a trailing node (todoapp AppPageHeader, compact layout).
export function AppPageHeader({ title, subtitle, trailing }: Props) {
  const styles = useStyles();
  return (
    <View style={styles.row}>
      <View style={styles.text}>
        <AppText variant="title" accessibilityRole="header">
          {title}
        </AppText>
        {subtitle ? (
          <AppText variant="bodyMedium" tone="muted">
            {subtitle}
          </AppText>
        ) : null}
      </View>
      {trailing}
    </View>
  );
}
