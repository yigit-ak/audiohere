// Trimmed copy of the shared mobile theme tokens (separate repos, no shared package). Only the tokens Audio Here
// needs. Font: Inter (bundled in android assets/fonts). `pending` is a new role.

import { Platform } from 'react-native';

// iOS resolves fontFamily by family or PostScript name; Android resolves by bundled file name.
const fontFamily = Platform.select({
  ios: {
    regular: 'Inter-Regular',
    medium: 'Inter-Medium',
    bold: 'Inter-Bold',
  },
  default: {
    regular: 'Inter_400Regular',
    medium: 'Inter_500Medium',
    bold: 'Inter_700Bold',
  },
}) as { regular: string; medium: string; bold: string };

const fontSize = { xs: 12, sm: 14, md: 16, xl: 28 } as const;

const lineHeightFor = (size: number) => Math.round(size * 1.25);

const typography = {
  fontFamily,
  fontSize,
  variants: {
    title: {
      fontFamily: fontFamily.bold,
      fontSize: fontSize.xl,
      lineHeight: lineHeightFor(fontSize.xl),
      letterSpacing: -0.7,
    },
    subtitle: {
      fontFamily: fontFamily.medium,
      fontSize: fontSize.md,
      lineHeight: lineHeightFor(fontSize.md),
    },
    body: {
      fontFamily: fontFamily.regular,
      fontSize: fontSize.sm,
      lineHeight: lineHeightFor(fontSize.sm),
    },
    bodyMedium: {
      fontFamily: fontFamily.medium,
      fontSize: fontSize.sm,
      lineHeight: lineHeightFor(fontSize.sm),
    },
    caption: {
      fontFamily: fontFamily.medium,
      fontSize: fontSize.xs,
      lineHeight: lineHeightFor(fontSize.xs),
    },
    heading: {
      fontFamily: fontFamily.bold,
      fontSize: fontSize.md,
      lineHeight: lineHeightFor(fontSize.md),
    },
    label: {
      fontFamily: fontFamily.bold,
      fontSize: fontSize.sm,
      lineHeight: lineHeightFor(fontSize.sm),
    },
    overline: {
      fontFamily: fontFamily.bold,
      fontSize: fontSize.xs,
      lineHeight: lineHeightFor(fontSize.xs),
      letterSpacing: 0.6,
      textTransform: 'uppercase',
    },
  },
} as const;

const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24 } as const;

const radius = { sm: 4, md: 12, lg: 16, full: 999 } as const;

const borderWidth = { thin: 1, medium: 2 } as const;

const disabledOpacity = 0.4;

const touchTarget = 44;

const input = {
  height: 48,
  radius: radius.md,
  borderWidth: borderWidth.thin,
  focusBorderWidth: borderWidth.medium,
  labelGap: 6,
} as const;

const button = {
  height: 48,
  radius: radius.lg,
  disabledOpacity,
  secondary: { borderWidth: borderWidth.thin },
  small: {
    height: 36,
    radius: radius.full,
    paddingHorizontal: 14,
    gap: 6,
  },
} as const;

const card = {
  radius: radius.lg,
  padding: spacing.lg,
  borderWidth: borderWidth.thin,
} as const;

const switchRow = {
  height: input.height,
  paddingHorizontal: spacing.md,
  radius: input.radius,
  borderWidth: input.borderWidth,
} as const;

const details = {
  rowHeight: input.height,
  paddingHorizontal: spacing.lg,
  gap: spacing.sm,
  borderWidth: borderWidth.thin,
  radius: radius.md,
} as const;

const voice = {
  meterHeight: 32,
  meterBarWidth: 4,
  meterBarMinHeight: 4,
} as const;

const status = { dotSize: 12 } as const;

// The page header (todoapp shell.pageHeader*) and the round mic action (todoapp voice.fab*).
const shell = { pageHeaderPaddingVertical: spacing.lg, pageHeaderGap: spacing.sm } as const;

const voiceFab = { size: 60, iconSize: 24 } as const;

const iconButton = { size: touchTarget, iconSize: 20, radius: radius.full } as const;

const segmented = { height: 36, radius: radius.full, gap: spacing.xs, paddingHorizontal: 14 } as const;

export type ColorScheme = 'light' | 'dark';

export type Palette = {
  primary: string;
  onPrimary: string;
  primaryPressed: string;
  background: string;
  surface: string;
  surfaceMuted: string;
  text: string;
  textMuted: string;
  textDisabled: string;
  textSubtle: string;
  border: string;
  focus: string;
  control: string;
  error: string;
  success: string;
  // Connecting / reconnecting (todoapp tag.orange.accent).
  pending: string;
  shadow: string;
};

export const palettes: Record<ColorScheme, Palette> = {
  light: {
    primary: '#111827',
    onPrimary: '#FFFFFF',
    primaryPressed: '#1F2937',
    background: '#F9FAFB',
    surface: '#FFFFFF',
    surfaceMuted: '#F3F4F6',
    text: '#111827',
    textMuted: '#6B7280',
    textDisabled: '#9CA3AF',
    textSubtle: '#6C7381',
    border: '#E5E7EB',
    focus: '#D1D5DB',
    control: '#89909D',
    error: '#DC2626',
    success: '#16A34A',
    pending: '#F97316',
    shadow: 'rgba(17, 24, 39, 0.25)',
  },
  dark: {
    primary: '#F9FAFB',
    onPrimary: '#111827',
    primaryPressed: '#E5E7EB',
    background: '#030712',
    surface: '#111827',
    surfaceMuted: '#1F2937',
    text: '#F9FAFB',
    textMuted: '#9CA3AF',
    textDisabled: '#6B7280',
    textSubtle: '#89909D',
    border: '#374151',
    focus: '#4B5563',
    control: '#6C7381',
    error: '#F87171',
    success: '#4ADE80',
    pending: '#FB923C',
    shadow: 'rgba(0, 0, 0, 0.6)',
  },
};

type SwitchThumbOverride = { thumbOff?: string; thumbOn?: string };

function buildColors(p: Palette, thumb: SwitchThumbOverride = {}) {
  return {
    ...p,
    input: {
      borderColor: p.control,
      background: p.surface,
      focusBorderColor: p.primary,
      errorBorderColor: p.error,
      disabledBackground: p.surfaceMuted,
      disabledTextColor: p.textDisabled,
      placeholderColor: p.textSubtle,
    },
    button: {
      primary: { background: p.primary, pressedBackground: p.primaryPressed, text: p.onPrimary },
      secondary: {
        background: p.surface,
        pressedBackground: p.surfaceMuted,
        text: p.text,
        borderColor: p.border,
      },
      text: { background: 'transparent', pressedBackground: p.surfaceMuted, text: p.text },
    },
    card: {
      borderColor: p.border,
      background: p.surface,
    },
    switchRow: {
      borderColor: p.border,
      background: p.surface,
      trackOff: p.control,
      trackOn: p.primary,
      thumb: p.surface,
      thumbOff: thumb.thumbOff ?? p.surface,
      thumbOn: thumb.thumbOn ?? p.surface,
    },
    details: {
      borderColor: p.border,
      pressedBackground: p.surfaceMuted,
    },
    voice: {
      meterColor: p.primary,
      fabBackground: p.primary,
      fabPressedBackground: p.primaryPressed,
      fabIconColor: p.onPrimary,
      fabShadow: `0 8px 24px -8px ${p.shadow}`,
    },
    segmented: {
      background: p.surfaceMuted,
      selectedBackground: p.primary,
      selectedText: p.onPrimary,
      text: p.text,
    },
  };
}

export type ThemeColors = ReturnType<typeof buildColors>;

export const themeColors: Record<ColorScheme, ThemeColors> = {
  light: buildColors(palettes.light),
  dark: buildColors(palettes.dark, {
    thumbOff: palettes.dark.primary,
    thumbOn: palettes.dark.surface,
  }),
};

export const tokens = {
  typography,
  spacing,
  radius,
  borderWidth,
  disabledOpacity,
  touchTarget,
  input,
  button,
  card,
  switchRow,
  details,
  voice,
  voiceFab,
  status,
  shell,
  iconButton,
  segmented,
} as const;

export type Tokens = typeof tokens;
