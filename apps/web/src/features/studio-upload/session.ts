import type { CompletedUpload, UploadFile, UploadTicket } from '@/features/studio-api/types';
import type { SelectedFile } from '@/features/studio-upload/files';
import { PutError, type PutTarget } from '@/features/studio-upload/put-file';
import { ApiError } from '@/lib/api/client';

export const UPLOAD_LIMITS = {
  /** Files registered with one request (the API's maximum). */
  registerBatch: 100,
  /** Files sent to the bucket at once. */
  concurrency: 4,
  retries: 3,
  /** Report uploads this often, so processing starts early and a closed tab loses little. */
  completeBatch: 20,
  completeAfterMs: 10_000,
  /** So many failures in a row mean something is wrong: stop instead of failing thousands. */
  pauseAfterFailures: 8,
} as const;

const BACKOFF_MS = [1000, 3000, 9000] as const;
const NOTIFY_EVERY_MS = 200;
const RATE_WINDOW_MS = 30_000;
const RATE_MIN_MS = 3000;
const SHOWN_FAILURES = 50;
const SHOWN_RECENT = 4;

const MESSAGES = {
  unreadable: 'The file could not be read. Check it is still there, then retry.',
  offline: 'The connection was lost. Retry.',
  refused: 'Storage did not accept the file. Retry.',
  notArrived: 'The file did not arrive. Retry to send it again.',
  damaged: 'The file arrived incomplete. Retry to send it again.',
  deleted: 'This photo was deleted while it was uploading.',
  failing: 'Uploads keep failing. Check the connection, then resume.',
  signedOut: 'You were signed out. Sign in again, then resume.',
  folderGone: 'This folder no longer exists, so the upload stopped.',
} as const;

export type ItemStatus =
  | 'waiting'
  | 'checking'
  | 'queued'
  | 'uploading'
  | 'confirming'
  | 'done'
  | 'duplicate'
  | 'failed';

export type SessionPhase = 'running' | 'paused' | 'finished' | 'stopped';

export interface UploadDeps {
  hash: (file: File) => Promise<string>;
  register: (folderId: string, files: UploadFile[]) => Promise<UploadTicket[]>;
  complete: (photoIds: string[]) => Promise<CompletedUpload[]>;
  put: (
    target: PutTarget,
    file: Blob,
    onProgress: (sentBytes: number) => void,
    signal: AbortSignal,
  ) => Promise<void>;
  wait: (ms: number) => Promise<void>;
  /** Resolves at once while the browser is online. */
  online: () => Promise<void>;
  now: () => number;
}

export interface UploadTarget {
  eventId: string;
  folderId: string;
  folderName: string;
}

interface Item extends SelectedFile {
  id: number;
  status: ItemStatus;
  sentBytes: number;
  checksum?: string;
  photoId?: string;
  error?: string;
}

export interface ItemView {
  id: number;
  name: string;
  status: ItemStatus;
  percent: number;
  error: string | null;
}

export interface UploadSnapshot extends UploadTarget {
  phase: SessionPhase;
  message: string | null;
  total: number;
  counts: Record<ItemStatus, number>;
  /** Files whose checksum is known. */
  checked: number;
  totalBytes: number;
  /** Bytes that need no further sending: sent now, earlier, or part of a file in flight. */
  sentBytes: number;
  secondsLeft: number | null;
  active: ItemView[];
  /** The first failures only; `counts.failed` has the number. */
  failures: ItemView[];
  recent: ItemView[];
}

const SETTLED: ReadonlySet<ItemStatus> = new Set(['confirming', 'done', 'duplicate']);

function view(item: Item): ItemView {
  return {
    id: item.id,
    name: item.name,
    status: item.status,
    percent: Math.floor((item.sentBytes / item.file.size) * 100),
    error: item.error ?? null,
  };
}

function isTransient(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 0 || error.status === 429 || error.status >= 500);
}

function putFailureText(error: unknown): string {
  if (error instanceof PutError) return error.status === 0 ? MESSAGES.offline : MESSAGES.refused;
  return error instanceof ApiError ? error.message : MESSAGES.refused;
}

/**
 * One upload into one folder: check (hash) files, register them in batches, send them straight to
 * the bucket a few at a time, and report them complete in batches. The server is the memory: choosing
 * the same files again registers them again, and it answers which are already there.
 *
 * Nothing here holds file contents; the hasher reads one file at a time and the browser streams
 * each upload from disk.
 */
export class UploadSession {
  private readonly items: Item[] = [];
  private readonly seen = new Set<string>();
  private readonly checksums = new Map<string, number>();
  private readonly counts: Record<ItemStatus, number> = {
    waiting: 0,
    checking: 0,
    queued: 0,
    uploading: 0,
    confirming: 0,
    done: 0,
    duplicate: 0,
    failed: 0,
  };
  private waiting: Item[] = [];
  private queued: { item: Item; ticket: UploadTicket }[] = [];
  private unconfirmed: Item[] = [];
  private readonly active = new Set<Item>();
  private readonly failures = new Set<Item>();
  private recent: Item[] = [];
  private preparing = false;
  private confirming = false;
  private unconfirmedSince = 0;
  private failuresInARow = 0;
  private checked = 0;
  private totalBytes = 0;
  private settledBytes = 0;
  private samples: { at: number; bytes: number }[] = [];
  private transferred = 0;
  private phase: SessionPhase = 'finished';
  private message: string | null = null;
  private readonly abort = new AbortController();
  private readonly listeners = new Set<() => void>();
  private snapshot: UploadSnapshot;
  private notifyTimer: ReturnType<typeof setTimeout> | undefined;

  constructor(
    readonly target: UploadTarget,
    private readonly deps: UploadDeps,
  ) {
    this.snapshot = this.takeSnapshot();
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = (): UploadSnapshot => this.snapshot;

  /** Adds files and starts. A file already in this upload is not added twice. */
  add(files: SelectedFile[]): void {
    if (this.phase === 'stopped') return;
    for (const file of files) {
      const key = `${file.path}\n${file.file.size}\n${file.file.lastModified}`;
      if (this.seen.has(key)) continue;
      this.seen.add(key);
      const item: Item = { ...file, id: this.items.length, status: 'waiting', sentBytes: 0 };
      this.items.push(item);
      this.waiting.push(item);
      this.counts.waiting += 1;
      this.totalBytes += file.file.size;
    }
    // Choosing files again is also a way to try the failed ones again.
    this.requeueFailures();
    if (this.phase === 'finished') this.phase = 'running';
    this.publish();
    this.pump();
  }

  /** Tries one failed file again, or all of them. */
  retry(id?: number): void {
    if (this.phase === 'stopped') return;
    if (id === undefined) this.requeueFailures();
    else {
      const item = this.items[id];
      if (item && this.failures.has(item)) this.requeue(item);
    }
    if (this.phase === 'finished') this.phase = 'running';
    this.publish();
    this.pump();
  }

  resume(): void {
    if (this.phase !== 'paused') return;
    this.phase = 'running';
    this.message = null;
    this.failuresInARow = 0;
    this.retry();
  }

  /** Gives up on the rest. What already reached the bucket is still reported. */
  cancel(): void {
    if (this.phase === 'stopped') return;
    this.stop(null);
  }

  private requeueFailures(): void {
    // Newest first, so the earliest failure ends up at the front of the line.
    for (const item of [...this.failures].reverse()) this.requeue(item);
  }

  private requeue(item: Item): void {
    this.failures.delete(item);
    item.error = undefined;
    item.sentBytes = 0;
    this.setStatus(item, 'waiting');
    this.waiting.unshift(item);
  }

  private setStatus(item: Item, status: ItemStatus): void {
    if (item.status === status) return;
    if (SETTLED.has(item.status)) this.settledBytes -= item.file.size;
    if (SETTLED.has(status)) this.settledBytes += item.file.size;
    this.counts[item.status] -= 1;
    this.counts[status] += 1;
    item.status = status;
    if (status === 'done' || status === 'duplicate') {
      this.recent = [item, ...this.recent].slice(0, SHOWN_RECENT);
    }
    this.notify();
  }

  private fail(item: Item, error: string): void {
    item.error = error;
    item.sentBytes = 0;
    // An identical file may now take its place.
    if (item.checksum && this.checksums.get(item.checksum) === item.id) {
      this.checksums.delete(item.checksum);
    }
    this.setStatus(item, 'failed');
    this.failures.add(item);
  }

  private countFailure(): void {
    this.failuresInARow += 1;
    if (this.failuresInARow >= UPLOAD_LIMITS.pauseAfterFailures) this.pause(MESSAGES.failing);
  }

  private pause(message: string): void {
    if (this.phase !== 'running') return;
    this.phase = 'paused';
    this.message = message;
    this.publish();
  }

  private stop(message: string | null): void {
    this.phase = 'stopped';
    this.message = message;
    this.abort.abort();
    this.reportArrived(this.unconfirmed.splice(0));
    this.publish();
  }

  /** The last report of a stopped upload. Many files can be waiting, behind a slow report. */
  private reportArrived(items: Item[]): void {
    const ids = items.flatMap((item) => item.photoId ?? []);
    for (let at = 0; at < ids.length; at += UPLOAD_LIMITS.registerBatch) {
      // Best effort: choosing the files again repeats whatever this misses.
      this.deps.complete(ids.slice(at, at + UPLOAD_LIMITS.registerBatch)).catch((error: unknown) => {
        if (!(error instanceof ApiError)) throw error;
      });
    }
  }

  /** Starts whatever there is room for. Called after every change. */
  private pump(): void {
    if (this.phase !== 'running') return;
    // Checking runs ahead of uploading by about one batch, so URLs are fresh when they are used.
    if (!this.preparing && this.waiting.length > 0 && this.queued.length < UPLOAD_LIMITS.registerBatch) {
      void this.prepare();
    }
    while (this.active.size < UPLOAD_LIMITS.concurrency) {
      const next = this.queued.shift();
      if (!next) break;
      void this.upload(next.item, next.ticket);
    }
    const idle =
      !this.preparing && this.waiting.length === 0 && this.queued.length === 0 && this.active.size === 0;
    const due =
      this.unconfirmed.length >= UPLOAD_LIMITS.completeBatch ||
      this.deps.now() - this.unconfirmedSince >= UPLOAD_LIMITS.completeAfterMs;
    if (!this.confirming && this.unconfirmed.length > 0 && (due || idle)) void this.confirm();
    if (idle && !this.confirming && this.unconfirmed.length === 0) {
      this.phase = 'finished';
      this.publish();
    }
  }

  /** Takes the next batch: checksums, then one registration. */
  private async prepare(): Promise<void> {
    this.preparing = true;
    const batch = this.waiting.splice(0, UPLOAD_LIMITS.registerBatch);
    const fresh: Item[] = [];
    for (const item of batch) {
      if (this.abort.signal.aborted) return;
      this.setStatus(item, 'checking');
      if (!item.checksum) {
        try {
          item.checksum = await this.deps.hash(item.file);
          this.checked += 1;
        } catch {
          this.fail(item, MESSAGES.unreadable);
          continue;
        }
      }
      const twin = this.checksums.get(item.checksum);
      if (twin !== undefined && twin !== item.id) {
        this.setStatus(item, 'duplicate');
        continue;
      }
      this.checksums.set(item.checksum, item.id);
      fresh.push(item);
    }
    if (fresh.length > 0) await this.register(fresh);
    this.preparing = false;
    this.pump();
  }

  private async register(batch: Item[]): Promise<void> {
    try {
      const tickets = await this.callApi(() => this.requestTickets(batch));
      batch.forEach((item, index) => {
        const ticket = tickets[index];
        if (!ticket) return this.fail(item, MESSAGES.refused);
        item.photoId = ticket.photo_id;
        if (ticket.action === 'duplicate') return this.setStatus(item, 'duplicate');
        this.setStatus(item, 'queued');
        this.queued.push({ item, ticket });
      });
    } catch (error) {
      this.registerFailed(error, batch);
    }
  }

  private registerFailed(thrown: unknown, batch: Item[]): void {
    const error = this.expectApiError(thrown);
    if (this.abort.signal.aborted) return;
    if (this.pauseIfRecoverable(error)) {
      // Back to the front of the line, in order, for when the upload resumes.
      for (const item of [...batch].reverse()) this.requeue(item);
      return;
    }
    const folderGone = error.status === 404;
    for (const item of batch) this.fail(item, folderGone ? MESSAGES.folderGone : error.message);
    if (folderGone) this.stop(MESSAGES.folderGone);
  }

  private expectApiError(error: unknown): ApiError {
    // Anything else is a bug, and must surface.
    if (!(error instanceof ApiError)) throw error;
    return error;
  }

  /** True when waiting or signing in again can fix it: the upload pauses and keeps the work. */
  private pauseIfRecoverable(error: ApiError): boolean {
    const signedOut = error.status === 401;
    if (!signedOut && !isTransient(error)) return false;
    this.pause(signedOut ? MESSAGES.signedOut : MESSAGES.failing);
    return true;
  }

  private requestTickets(batch: Item[]): Promise<UploadTicket[]> {
    return this.deps.register(
      this.target.folderId,
      batch.map((item) => ({
        filename: item.name,
        bytes: item.file.size,
        // `register` is only called once the checksum is known.
        sha256: item.checksum ?? '',
        content_type: item.contentType,
      })),
    );
  }

  private async upload(item: Item, first: UploadTicket): Promise<void> {
    this.active.add(item);
    this.setStatus(item, 'uploading');
    try {
      await this.send(item, first);
    } finally {
      this.active.delete(item);
      this.notify();
      this.pump();
    }
  }

  private async send(item: Item, first: UploadTicket): Promise<void> {
    let ticket = first;
    for (let attempt = 0; ; attempt += 1) {
      await this.deps.online();
      if (this.abort.signal.aborted) return;
      item.sentBytes = 0;
      try {
        if (!ticket.put_url) return this.setStatus(item, 'duplicate');
        await this.deps.put(
          { url: ticket.put_url, headers: ticket.headers },
          item.file,
          (sent) => this.progress(item, sent),
          this.abort.signal,
        );
        this.failuresInARow = 0;
        this.setStatus(item, 'confirming');
        if (this.unconfirmed.length === 0) this.unconfirmedSince = this.deps.now();
        this.unconfirmed.push(item);
        return;
      } catch (error) {
        if (this.abort.signal.aborted) return;
        if (!(error instanceof PutError || error instanceof ApiError)) {
          this.fail(item, MESSAGES.refused);
          throw error;
        }
        const delay = BACKOFF_MS[attempt];
        if (attempt >= UPLOAD_LIMITS.retries || delay === undefined) {
          this.fail(item, putFailureText(error));
          this.countFailure();
          return;
        }
        item.sentBytes = 0;
        await this.deps.wait(delay);
        // A refused URL has usually expired: ask for a new one.
        if (error instanceof PutError && (error.status === 400 || error.status === 403)) {
          try {
            const [renewed] = await this.callApi(() => this.requestTickets([item]));
            if (renewed) ticket = renewed;
          } catch (renewError) {
            this.registerFailed(renewError, [item]);
            return;
          }
        }
      }
    }
  }

  private progress(item: Item, sentBytes: number): void {
    this.transferred += Math.max(0, sentBytes - item.sentBytes);
    item.sentBytes = Math.min(sentBytes, item.file.size);
    this.notify();
  }

  private async confirm(): Promise<void> {
    this.confirming = true;
    const batch = this.unconfirmed.splice(0, UPLOAD_LIMITS.registerBatch);
    this.unconfirmedSince = this.deps.now();
    try {
      await this.report(batch);
    } catch (thrown) {
      const error = this.expectApiError(thrown);
      // One deleted photo rejects the whole request: ask one by one.
      if (error.status === 404 && batch.length > 1) await this.reportOneByOne(batch);
      else this.reportFailed(error, batch);
    }
    this.confirming = false;
    this.pump();
  }

  private async report(batch: Item[]): Promise<void> {
    const ids = batch.flatMap((item) => item.photoId ?? []);
    this.settle(batch, await this.callApi(() => this.deps.complete(ids)));
  }

  private async reportOneByOne(batch: Item[]): Promise<void> {
    for (const [index, item] of batch.entries()) {
      try {
        await this.report([item]);
      } catch (thrown) {
        const error = this.expectApiError(thrown);
        if (error.status !== 404) return this.reportFailed(error, batch.slice(index));
        this.fail(item, MESSAGES.deleted);
      }
    }
  }

  private reportFailed(error: ApiError, batch: Item[]): void {
    if (this.abort.signal.aborted) return;
    // The files are in the bucket: reporting them again later is enough.
    if (this.pauseIfRecoverable(error)) {
      this.unconfirmed.unshift(...batch);
      return;
    }
    const message = error.status === 404 ? MESSAGES.deleted : error.message;
    for (const item of batch) this.fail(item, message);
  }

  private settle(batch: Item[], results: CompletedUpload[]): void {
    const statuses = new Map(results.map((result) => [result.photo_id, result.status]));
    for (const item of batch) {
      const status = statuses.get(item.photoId ?? '');
      if (status === undefined || status === 'pending_upload') this.fail(item, MESSAGES.notArrived);
      // The size differs from what was registered.
      else if (status === 'failed') this.fail(item, MESSAGES.damaged);
      else this.setStatus(item, 'done');
    }
  }

  private async callApi<T>(call: () => Promise<T>): Promise<T> {
    for (let attempt = 0; ; attempt += 1) {
      await this.deps.online();
      try {
        return await call();
      } catch (error) {
        const delay = BACKOFF_MS[attempt];
        if (!isTransient(error) || attempt >= UPLOAD_LIMITS.retries || delay === undefined) {
          throw error;
        }
        await this.deps.wait(delay);
      }
    }
  }

  private secondsLeft(remaining: number): number | null {
    const now = this.deps.now();
    this.samples.push({ at: now, bytes: this.transferred });
    this.samples = this.samples.filter((sample) => now - sample.at <= RATE_WINDOW_MS);
    const oldest = this.samples[0];
    if (!oldest || now - oldest.at < RATE_MIN_MS) return null;
    const perMs = (this.transferred - oldest.bytes) / (now - oldest.at);
    return perMs > 0 ? remaining / perMs / 1000 : null;
  }

  private takeSnapshot(): UploadSnapshot {
    // One that just failed or arrived is still being wound up: it is listed elsewhere.
    const inFlight = [...this.active].filter((item) => item.status === 'uploading');
    const sentBytes = this.settledBytes + inFlight.reduce((sum, item) => sum + item.sentBytes, 0);
    return {
      ...this.target,
      phase: this.phase,
      message: this.message,
      total: this.items.length,
      counts: { ...this.counts },
      checked: this.checked,
      totalBytes: this.totalBytes,
      sentBytes,
      secondsLeft: this.phase === 'running' ? this.secondsLeft(this.totalBytes - sentBytes) : null,
      active: inFlight.map(view),
      failures: [...this.failures].slice(0, SHOWN_FAILURES).map(view),
      recent: this.recent.map(view),
    };
  }

  /** At most a few times a second: thousands of progress events must not each redraw the page. */
  private notify(): void {
    this.notifyTimer ??= setTimeout(() => this.publish(), NOTIFY_EVERY_MS);
  }

  private publish(): void {
    clearTimeout(this.notifyTimer);
    this.notifyTimer = undefined;
    this.snapshot = this.takeSnapshot();
    for (const listener of this.listeners) listener();
  }
}
