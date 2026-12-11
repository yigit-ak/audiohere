import { View } from 'react-native';
import Svg, { Line, Path, Polygon, Rect } from 'react-native-svg';

// Icons are Feather's outline glyphs (names follow Feather: "mic", "mic-off", "square", "volume-2",
// "volume-x") drawn with react-native-svg.
export type AppIconName = 'mic' | 'mic-off' | 'stop' | 'volume' | 'volume-x';

export type AppIconProps = {
  name: AppIconName;
  size: number;
  color: string;
};

// One icon of the app. Its box is exactly size x size.
export function AppIcon({ name, size, color }: AppIconProps) {
  return (
    <View style={{ width: size, height: size }} accessibilityElementsHidden importantForAccessibility="no">
      <Svg
        width={size}
        height={size}
        viewBox="0 0 24 24"
        fill="none"
        stroke={color}
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {name === 'mic-off' ? (
          <>
            <Line x1={1} y1={2} x2={23} y2={22} />
            <Path d="M9 9v3a3 3 0 0 0 5.12 2.12M15 9.34V4a3 3 0 0 0-5.94-.6" />
            <Path d="M17 16.95A7 7 0 0 1 5 12v-2m14 0v2a7 7 0 0 1-.11 1.23" />
            <Line x1={12} y1={19} x2={12} y2={23} />
            <Line x1={8} y1={23} x2={16} y2={23} />
          </>
        ) : name === 'stop' ? (
          <Rect x={5} y={5} width={14} height={14} rx={2} />
        ) : name === 'volume' ? (
          <>
            <Polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
            <Path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07" />
          </>
        ) : name === 'volume-x' ? (
          <>
            <Polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
            <Line x1={23} y1={9} x2={17} y2={15} />
            <Line x1={17} y1={9} x2={23} y2={15} />
          </>
        ) : (
          <>
            <Rect x={9} y={2} width={6} height={13} rx={3} />
            <Path d="M19 10v2a7 7 0 0 1-14 0v-2" />
            <Line x1={12} y1={19} x2={12} y2={23} />
          </>
        )}
      </Svg>
    </View>
  );
}
