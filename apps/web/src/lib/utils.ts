import { type ClassValue, clsx } from 'clsx';
import { extendTailwindMerge } from 'tailwind-merge';

// tailwind-merge only knows Tailwind's default scales, so it is told about the token-backed ones.
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      spacing: ['control', 'control-sm', 'control-lg', 'gutter', 'stack', 'section'],
      radius: ['control', 'surface', 'tile', 'capture', 'box', 'arch'],
      text: ['body', 'cover'],
      shadow: ['raised', 'overlay'],
    },
  },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
