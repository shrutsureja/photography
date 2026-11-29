/**
 * The fields of the API's `Photo` that grid and viewer need (docs/architecture/api-contract.md), so an
 * API item can be passed in as it is. Replace with a `Pick<>` of the generated schema once it exists.
 */
export interface GalleryPhoto {
  id: string;
  width: number;
  height: number;
  thumb_url: string;
  preview_url: string;
}
