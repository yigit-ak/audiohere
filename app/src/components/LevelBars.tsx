import React, {useEffect, useState} from 'react';
import {View} from 'react-native';
import {makeStyles, tokens, useColors} from '../theme';

export const BAR_COUNT = 16;
const MAX_HEIGHT = tokens.voice.meterHeight;
const MIN_HEIGHT = tokens.voice.meterBarMinHeight;

/** Appends the newest level and drops the oldest, keeping BAR_COUNT entries. */
export function pushLevel(hist: number[], level: number): number[] {
  const v = Math.min(1, Math.max(0, level || 0));
  return [...hist, v].slice(-BAR_COUNT);
}

export function emptyHistory(): number[] {
  return new Array(BAR_COUNT).fill(0);
}

type Props = {
  /** Changes identity on every poll so each poll pushes one sample. */
  sample: unknown;
  level: number;
  streaming: boolean;
  muted: boolean;
};

export function LevelBars({sample, level, streaming, muted}: Props) {
  const [hist, setHist] = useState<number[]>(emptyHistory);

  useEffect(() => {
    setHist(h => pushLevel(h, streaming ? level : 0));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sample]);

  const c = useColors();
  const styles = useStyles();
  const color = muted ? c.textDisabled : c.voice.meterColor;
  return (
    <View style={styles.row}>
      {hist.map((v, i) => (
        <View
          key={i}
          style={[
            styles.bar,
            {
              height: MIN_HEIGHT + v * (MAX_HEIGHT - MIN_HEIGHT),
              backgroundColor: color,
            },
          ]}
        />
      ))}
    </View>
  );
}

const useStyles = makeStyles(() => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    height: MAX_HEIGHT,
  },
  bar: {width: tokens.voice.meterBarWidth, borderRadius: tokens.radius.sm / 2},
}));
