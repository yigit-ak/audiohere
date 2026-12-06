jest.mock('@react-native-async-storage/async-storage', () => ({
  getItem: jest.fn(),
  setItem: jest.fn(),
}));

import {BAR_COUNT, emptyHistory, pushLevel} from '../src/components/LevelBars';

describe('pushLevel', () => {
  it('keeps 16 entries, newest last, oldest dropped', () => {
    let h = emptyHistory();
    expect(h).toHaveLength(BAR_COUNT);
    for (let i = 1; i <= 40; i++) {
      h = pushLevel(h, i / 100);
      expect(h).toHaveLength(16);
    }
    expect(h[15]).toBeCloseTo(0.4);
    expect(h[0]).toBeCloseTo(0.25);
  });

  it('clamps out-of-range values', () => {
    expect(pushLevel([], 2)).toEqual([1]);
    expect(pushLevel([], -1)).toEqual([0]);
  });
});
