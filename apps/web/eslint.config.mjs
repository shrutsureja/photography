import nextCoreWebVitals from 'eslint-config-next/core-web-vitals';
import nextTypescript from 'eslint-config-next/typescript';

const RAW_COLOR = String.raw`/#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|\b(rgba?|hsla?|oklch|oklab)\(/`;
const DEFAULT_PALETTE = String.raw`/\b(bg|text|border|fill|stroke|ring|outline|from|via|to)-(white|black|(slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3})\b/`;

/** The design-system rules that a machine can check (.claude/rules/design-system.md). */
const designRules = [
  {
    selector: "JSXAttribute[name.name='asChild']",
    message: 'This is Base UI shadcn: compose with the render prop, not asChild.',
  },
  ...['Literal[value=', 'TemplateElement[value.raw='].flatMap((node) => [
    {
      selector: `${node}${RAW_COLOR}]`,
      message: 'No raw colours in code. Use a token from src/styles/tokens.css.',
    },
    {
      selector: `${node}${DEFAULT_PALETTE}]`,
      message: 'Tailwind default colours are removed. Use a token colour such as bg-primary.',
    },
  ]),
];

const config = [
  ...nextCoreWebVitals,
  ...nextTypescript,
  { ignores: ['.next/**', 'next-env.d.ts', 'src/lib/api/schema.d.ts'] },
  {
    files: ['src/**/*.{ts,tsx}'],
    // Fixtures stand in for image files, and the token test reads colour values.
    ignores: ['src/**/mock-photos.ts', 'src/**/*.test.{ts,tsx}'],
    rules: {
      'no-restricted-syntax': ['error', ...designRules],
      'no-restricted-imports': [
        'error',
        {
          paths: [
            {
              name: 'next/image',
              message: 'Use a plain <img> with the API URLs (.claude/rules/frontend.md).',
            },
            { name: 'cn', message: "Import cn from '@/lib/utils', which knows the token scales." },
          ],
        },
      ],
    },
  },
];

export default config;
