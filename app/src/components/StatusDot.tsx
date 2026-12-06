import React from 'react';
import {Text, View} from 'react-native';
import {StatusInput, StatusTone, statusView} from '../status';
import {makeStyles, tokens, useColors} from '../theme';
import type {ThemeColors} from '../theme';

const toneColor = (c: ThemeColors, tone: StatusTone): string => {
  switch (tone) {
    case 'success':
      return c.success;
    case 'error':
      return c.error;
    case 'pending':
      return c.pending;
    default:
      return c.textMuted;
  }
};

export function StatusDot({st}: {st: StatusInput | null}) {
  const c = useColors();
  const styles = useStyles();
  const {tone, label} = statusView(st);
  return (
    <View style={styles.row}>
      <View style={[styles.dot, {backgroundColor: toneColor(c, tone)}]} />
      <Text style={styles.label}>{label}</Text>
    </View>
  );
}

const useStyles = makeStyles(c => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: tokens.spacing.sm,
  },
  dot: {
    width: tokens.status.dotSize,
    height: tokens.status.dotSize,
    borderRadius: tokens.status.dotSize / 2,
  },
  label: {...tokens.typography.variants.heading, color: c.text},
}));
