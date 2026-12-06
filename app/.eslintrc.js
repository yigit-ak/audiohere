module.exports = {
  root: true,
  extends: '@react-native',
  overrides: [
    {
      // DS-01 enforcement: no colour literals or inline styles in restyled UI.
      // Tests and src/theme (token file) are intentionally outside this scope.
      files: [
        'App.tsx',
        'src/screens/**/*.{ts,tsx}',
        'src/components/**/*.{ts,tsx}',
        'src/ui/**/*.{ts,tsx}',
      ],
      rules: {
        'react-native/no-color-literals': 'error',
        'react-native/no-inline-styles': 'error',
      },
    },
  ],
};
