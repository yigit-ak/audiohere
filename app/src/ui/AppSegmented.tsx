import { Pressable, View } from 'react-native';

import { makeStyles, tokens } from '../theme';
import { AppText } from './AppText';

type Props<T extends string> = {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  disabled?: boolean;
};

const useStyles = makeStyles((c) => ({
  row: {
    flexDirection: 'row',
    gap: tokens.segmented.gap,
    padding: tokens.segmented.gap,
    borderRadius: tokens.segmented.radius,
    backgroundColor: c.segmented.background,
  },
  item: {
    flex: 1,
    height: tokens.segmented.height - tokens.segmented.gap * 2,
    borderRadius: tokens.segmented.radius,
    alignItems: 'center',
    justifyContent: 'center',
  },
  disabled: { opacity: tokens.disabledOpacity },
  selected: { backgroundColor: c.segmented.selectedBackground },
  label: { color: c.segmented.text },
  selectedLabel: { color: c.segmented.selectedText },
}));

// A pill-shaped choice of one value (todoapp AppSegmentedControl).
export function AppSegmented<T extends string>({ options, value, onChange, disabled = false }: Props<T>) {
  const styles = useStyles();
  return (
    <View style={[styles.row, disabled && styles.disabled]} accessibilityRole="radiogroup">
      {options.map((o) => {
        const selected = o.value === value;
        return (
          <Pressable
            key={o.value}
            accessibilityRole="radio"
            accessibilityState={{ selected, disabled }}
            disabled={disabled}
            onPress={() => onChange(o.value)}
            style={[styles.item, selected && styles.selected]}
          >
            <AppText variant="label" style={selected ? styles.selectedLabel : styles.label}>
              {o.label}
            </AppText>
          </Pressable>
        );
      })}
    </View>
  );
}
