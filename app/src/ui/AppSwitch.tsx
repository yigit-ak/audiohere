import { Switch, View, type StyleProp, type ViewStyle } from 'react-native';

import { makeStyles, tokens, useColors } from '../theme';
import { AppText } from './AppText';

type Props = {
  label: string;
  value: boolean;
  onValueChange: (value: boolean) => void;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
};

const useStyles = makeStyles((c) => ({
  row: {
    minHeight: tokens.switchRow.height,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: tokens.spacing.md,
    paddingHorizontal: tokens.switchRow.paddingHorizontal,
    borderRadius: tokens.switchRow.radius,
    borderWidth: tokens.switchRow.borderWidth,
    borderColor: c.switchRow.borderColor,
    backgroundColor: c.switchRow.background,
  },
  label: { flex: 1 },
  disabled: { opacity: tokens.disabledOpacity },
}));

export function AppSwitch({ label, value, onValueChange, disabled = false, style }: Props) {
  const styles = useStyles();
  const c = useColors();
  return (
    <View style={[styles.row, disabled && styles.disabled, style]}>
      <AppText variant="subtitle" style={styles.label}>
        {label}
      </AppText>
      <Switch
        accessibilityLabel={label}
        value={value}
        onValueChange={onValueChange}
        disabled={disabled}
        trackColor={{ false: c.switchRow.trackOff, true: c.switchRow.trackOn }}
        thumbColor={value ? c.switchRow.thumbOn : c.switchRow.thumbOff}
      />
    </View>
  );
}
