import { Pressable } from 'react-native';

import { makeStyles, tokens, useColors } from '../theme';
import { AppIcon, type AppIconName } from './AppIcon';

type Props = {
  onPress: () => void;
  accessibilityLabel: string;
  icon?: AppIconName;
  disabled?: boolean;
};

const useStyles = makeStyles((c) => ({
  button: {
    width: tokens.voiceFab.size,
    height: tokens.voiceFab.size,
    borderRadius: tokens.voiceFab.size / 2,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: c.voice.fabBackground,
    boxShadow: c.voice.fabShadow,
  },
  pressed: { backgroundColor: c.voice.fabPressedBackground },
  disabled: { opacity: tokens.disabledOpacity },
}));

// The round primary action with a mic (todoapp AppMicButton).
export function AppMicButton({ onPress, accessibilityLabel, icon = 'mic', disabled = false }: Props) {
  const styles = useStyles();
  const c = useColors();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [styles.button, pressed && !disabled && styles.pressed, disabled && styles.disabled]}
    >
      <AppIcon name={icon} size={tokens.voiceFab.iconSize} color={c.voice.fabIconColor} />
    </Pressable>
  );
}
