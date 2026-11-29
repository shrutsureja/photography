/** The same rule as the API: 7 to 15 digits, ignoring spaces, hyphens, dots and brackets. */
export function isValidPhone(raw: string): boolean {
  return /^\+?\d{7,15}$/.test(raw.replace(/[\s\-().]/g, ''));
}
