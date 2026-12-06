import { useState } from 'react';
import { TextInput, View, type StyleProp, type TextInputProps, type ViewStyle } from 'react-native';

import { makeStyles, tokens, useColors } from '../theme';
import { AppText } from './AppText';

type Props = Omit<TextInputProps, 'style' | 'placeholderTextColor'> & {
  label?: string;
  error?: string;
  style?: StyleProp<ViewStyle>;
};

const useStyles = makeStyles((c) => ({
  wrap: { gap: tokens.input.labelGap },
  field: {
    height: tokens.input.height,
    borderRadius: tokens.input.radius,
    borderWidth: tokens.input.borderWidth,
    borderColor: c.input.borderColor,
    backgroundColor: c.input.background,
    color: c.text,
    paddingHorizontal: tokens.spacing.lg - tokens.input.borderWidth,
    fontSize: tokens.typography.fontSize.md,
  },
  focused: {
    borderWidth: tokens.input.focusBorderWidth,
    borderColor: c.input.focusBorderColor,
    paddingHorizontal: tokens.spacing.lg - tokens.input.focusBorderWidth,
  },
  errored: { borderColor: c.input.errorBorderColor },
  disabled: {
    backgroundColor: c.input.disabledBackground,
    color: c.input.disabledTextColor,
  },
}));

export function AppTextInput({ label, error, style, editable = true, onFocus, onBlur, ...rest }: Props) {
  const styles = useStyles();
  const c = useColors();
  const [focused, setFocused] = useState(false);

  return (
    <View style={[styles.wrap, style]}>
      {label ? <AppText variant="label">{label}</AppText> : null}
      <TextInput
        accessibilityLabel={label}
        placeholderTextColor={c.input.placeholderColor}
        editable={editable}
        {...rest}
        onFocus={(e) => {
          setFocused(true);
          onFocus?.(e);
        }}
        onBlur={(e) => {
          setFocused(false);
          onBlur?.(e);
        }}
        style={[
          styles.field,
          focused && styles.focused,
          error ? styles.errored : null,
          !editable && styles.disabled,
        ]}
      />
      {error ? (
        <AppText variant="caption" tone="error">
          {error}
        </AppText>
      ) : null}
    </View>
  );
}
