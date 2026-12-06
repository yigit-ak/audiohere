import type { ReactNode } from 'react';
import { View, type StyleProp, type ViewStyle } from 'react-native';

import { makeStyles, tokens } from '../theme';

type Props = { children?: ReactNode; style?: StyleProp<ViewStyle> };

const useStyles = makeStyles((c) => ({
  card: {
    padding: tokens.card.padding,
    borderRadius: tokens.card.radius,
    borderWidth: tokens.card.borderWidth,
    borderColor: c.card.borderColor,
    backgroundColor: c.card.background,
    gap: tokens.spacing.md,
  },
}));

export function AppCard({ children, style }: Props) {
  const styles = useStyles();
  return <View style={[styles.card, style]}>{children}</View>;
}
