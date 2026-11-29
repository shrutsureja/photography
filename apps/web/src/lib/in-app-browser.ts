/** Browsers inside chat and social apps, where the camera and downloads often fail. */
const APP_MARKERS = /WhatsApp|FBAN|FBAV|Instagram|Line\/|; wv\)/i;
const IOS = /iPhone|iPad|iPod/;

export function isInAppBrowser(userAgent: string): boolean {
  if (APP_MARKERS.test(userAgent)) return true;
  // Every real iOS browser ends in a Safari token; an app's web view does not.
  return IOS.test(userAgent) && !/Safari\//.test(userAgent);
}
