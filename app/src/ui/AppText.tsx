import type { ReactNode } from 'react';
import { Text, type StyleProp, type TextProps, type TextStyle } from 'react-native';

import { makeStyles, tokens } from '../theme';

export type TextVariant = keyof typeof tokens.typography.variants;
export type TextTone = 'default' | 'muted' | 'error' | 'success';

type Props = Omit<TextProps, 'style'> & {
  variant?: TextVariant;
  tone?: TextTone;
  style?: StyleProp<TextStyle>;
  children?: ReactNode;
};

const useStyles = makeStyles((c) => ({
  default: { color: c.text },
  muted: { color: c.textMuted },
  error: { color: c.error },
  success: { color: c.success },
}));

const variantStyles = tokens.typography.variants;

export function AppText({ variant = 'body', tone = 'default', style, children, ...rest }: Props) {
  const styles = useStyles();
  return (
    <Text {...rest} style={[variantStyles[variant], styles[tone], style]}>
      {children}
    </Text>
  );
}
