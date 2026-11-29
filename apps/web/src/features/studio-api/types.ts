import type { components } from '@/lib/api/schema';

type Schemas = components['schemas'];

export type User = Schemas['User'];
/** The API's `Event`, renamed so it cannot be confused with the DOM's. */
export type StudioEvent = Schemas['Event'];
export type EventCreate = Schemas['EventCreate'];
export type EventUpdate = Schemas['EventUpdate'];
export type EventTheme = Schemas['EventTheme'];
export type Folder = Schemas['Folder'];
export type FolderUpdate = Schemas['FolderUpdate'];
export type UnlockCode = Schemas['UnlockCode'];
export type StudioPhoto = Schemas['StudioPhoto'];
export type PhotoStatus = Schemas['PhotoStatus'];
export type Progress = Schemas['Progress'];
export type UploadFile = Schemas['UploadFile'];
export type ContentType = Schemas['ContentType'];
export type UploadTicket = Schemas['UploadTicket'];
export type CompletedUpload = Schemas['CompletedUpload'];
export type Stats = Schemas['Stats'];
export type Ratio = Schemas['Ratio'];
export type Percentiles = Schemas['Percentiles'];
export type OpsStatus = Schemas['OpsStatus'];
export type JobKind = Schemas['JobKind'];

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}
