export interface HashRequest {
  id: number;
  file: File;
}

/** `sha256` is null when the file could not be read. */
export interface HashReply {
  id: number;
  sha256: string | null;
}
