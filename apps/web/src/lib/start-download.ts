/**
 * Starts a download from a presigned URL. The bucket answers with `Content-Disposition: attachment`,
 * so following the link saves the file and the page stays. Use the URL at once and keep no copy.
 */
export function startDownload(url: string): void {
  const link = document.createElement('a');
  link.href = url;
  link.rel = 'noopener';
  link.click();
}
