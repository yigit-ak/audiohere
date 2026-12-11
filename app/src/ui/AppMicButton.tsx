import { Pressable } from 'react-native';

import { makeStyles, tokens, useColors } from '../theme';
import { AppIcon, type AppIconName } from './AppIcon';

type Props = {
  onPress: () => void;
  accessibilityLabel: string;
  icon?: AppIconName;
  disabled?: boolean;
  size?: number;
  iconSize?: number;
};

const useStyles = makeStyles((c) => ({
  button: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: c.voice.fabBackground,
    boxShadow: c.voice.fabShadow,
  },
  pressed: { backgroundColor: c.voice.fabPressedBackground },
  disabled: { opacity: tokens.disabledOpacity },
}));

// The round primary action with a mic (todoapp AppMicButton). Defaults to the large voice FAB
// size, but `size`/`iconSize` can be overridden for smaller secondary icon buttons (e.g. mute).
export function AppMicButton({
  onPress,
  accessibilityLabel,
  icon = 'mic',
  disabled = false,
  size = tokens.voiceFab.size,
  iconSize = tokens.voiceFab.iconSize,
}: Props) {
  const styles = useStyles();
  const c = useColors();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        { width: size, height: size, borderRadius: size / 2 },
        pressed && !disabled && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      <AppIcon name={icon} size={iconSize} color={c.voice.fabIconColor} />
    </Pressable>
  );
}
