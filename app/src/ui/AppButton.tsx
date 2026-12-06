import { ActivityIndicator, Pressable, type StyleProp, type ViewStyle } from 'react-native';

import { makeStyles, tokens, useColors } from '../theme';
import { AppText } from './AppText';

export type ButtonVariant = 'primary' | 'secondary' | 'text';
export type ButtonSize = 'md' | 'sm';

type Props = {
  title: string;
  onPress: () => void;
  variant?: ButtonVariant;
  size?: ButtonSize;
  disabled?: boolean;
  loading?: boolean;
  style?: StyleProp<ViewStyle>;
  accessibilityLabel?: string;
};

const useStyles = makeStyles((c) => ({
  base: {
    height: tokens.button.height,
    borderRadius: tokens.button.radius,
    alignItems: 'center',
    justifyContent: 'center',
    flexDirection: 'row',
    paddingHorizontal: tokens.spacing.lg,
    gap: tokens.spacing.sm,
  },
  small: {
    height: tokens.button.small.height,
    borderRadius: tokens.button.small.radius,
    paddingHorizontal: tokens.button.small.paddingHorizontal,
    gap: tokens.button.small.gap,
  },
  disabled: { opacity: tokens.button.disabledOpacity },
  primary: { backgroundColor: c.button.primary.background },
  primaryPressed: { backgroundColor: c.button.primary.pressedBackground },
  secondary: {
    backgroundColor: c.button.secondary.background,
    borderWidth: tokens.button.secondary.borderWidth,
    borderColor: c.button.secondary.borderColor,
  },
  secondaryPressed: { backgroundColor: c.button.secondary.pressedBackground },
  text: { backgroundColor: c.button.text.background },
  textPressed: { backgroundColor: c.button.text.pressedBackground },
  primaryLabel: { color: c.button.primary.text },
  secondaryLabel: { color: c.button.secondary.text },
  textLabel: { color: c.button.text.text },
}));

export function AppButton({
  title,
  onPress,
  variant = 'primary',
  size = 'md',
  disabled = false,
  loading = false,
  style,
  accessibilityLabel,
}: Props) {
  const styles = useStyles();
  const c = useColors();
  const inactive = disabled || loading;
  const spinnerColor = c.button[variant].text;
  const labelStyle =
    variant === 'primary' ? styles.primaryLabel : variant === 'secondary' ? styles.secondaryLabel : styles.textLabel;
  const pressedStyle =
    variant === 'primary' ? styles.primaryPressed : variant === 'secondary' ? styles.secondaryPressed : styles.textPressed;

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? title}
      accessibilityState={{ disabled: inactive, busy: loading }}
      disabled={inactive}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        size === 'sm' && styles.small,
        styles[variant],
        pressed && pressedStyle,
        disabled && styles.disabled,
        style,
      ]}
    >
      {loading ? <ActivityIndicator size="small" color={spinnerColor} /> : null}
      <AppText variant="label" style={labelStyle}>
        {title}
      </AppText>
    </Pressable>
  );
}
