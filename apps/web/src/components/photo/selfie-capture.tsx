'use client';

import { CameraIcon, CameraOffIcon, ClockIcon, ImageIcon, TriangleAlertIcon } from 'lucide-react';
import { type ChangeEvent, useCallback, useEffect, useRef, useState } from 'react';

import { fileToJpeg, frameToJpeg } from '@/components/photo/selfie-jpeg';
import { type CameraProblem, isCameraSupported, useCamera } from '@/components/photo/use-camera';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { cn } from '@/lib/utils';

/** Matches the API's rejection codes (docs/architecture/api-contract.md). */
export const SELFIE_REJECTIONS = {
  no_face: {
    title: 'We could not see a face',
    advice: 'Face the light and fit your whole face inside the oval.',
  },
  multiple_faces: {
    title: 'More than one face',
    advice: 'Take the selfie with only you in the frame.',
  },
  face_too_small: {
    title: 'Your face is too far away',
    advice: 'Hold the phone closer and try again.',
  },
  unreadable: {
    title: 'That photo could not be read',
    advice: 'Use a JPEG, PNG or WebP photo.',
  },
  consent_required: {
    title: 'Consent is needed to search',
    advice: 'Go back and agree to face matching first.',
  },
} as const;

export type SelfieRejection = keyof typeof SELFIE_REJECTIONS;

export function isSelfieRejection(code: string): code is SelfieRejection {
  return Object.hasOwn(SELFIE_REJECTIONS, code);
}

/** Limits from docs/features/face-search.md. */
export const SELFIE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const;
export const SELFIE_MAX_BYTES = 10 * 1024 * 1024;

export type SelfieSource = 'camera' | 'file';

export interface SelfieProblem {
  title: string;
  advice: string;
}

type FileProblem = 'type' | 'size';

const FILE_PROBLEMS: Record<FileProblem, SelfieProblem> = {
  type: SELFIE_REJECTIONS.unreadable,
  size: { title: 'That photo is over 10 MB', advice: 'Pick a smaller photo or take a new selfie.' },
};

const CAMERA_PROBLEMS: Record<CameraProblem, SelfieProblem> = {
  denied: {
    title: 'The camera is blocked',
    advice: 'Allow the camera in your browser, or use your phone camera below.',
  },
  unavailable: {
    title: 'The camera did not start',
    advice: 'Use your phone camera or pick a photo below.',
  },
};

interface Selfie {
  blob: Blob;
  previewUrl: string;
  /** A camera preview is shown as in a mirror. A chosen photo is shown as it is. */
  mirrored: boolean;
}

export interface SelfieCaptureProps {
  /** The selfie stays in memory. Send it to the search endpoint and keep no copy. */
  onSubmit: (selfie: Blob) => void;
  isSearching?: boolean;
  /** Set while the server is busy: seconds until the search is sent again. */
  retryInSeconds?: number | null;
  /** Stops a running search. */
  onCancel?: () => void;
  /** Why the API refused the last selfie. */
  rejection?: SelfieRejection | null;
  /** The search failed for a reason that is not the picture; the same selfie can be sent again. */
  problem?: SelfieProblem | null;
  /** Called when the person starts over, so the caller can clear `rejection` and `problem`. */
  onRetake?: () => void;
  /** Called when the person opens the camera or the file picker. */
  onSource?: (source: SelfieSource) => void;
  className?: string;
}

export function SelfieCapture({
  onSubmit,
  isSearching = false,
  retryInSeconds = null,
  onCancel,
  rejection = null,
  problem = null,
  onRetake,
  onSource,
  className,
}: SelfieCaptureProps) {
  const camera = useCamera();
  const [selfie, setSelfie] = useState<Selfie | null>(null);
  const [fileProblem, setFileProblem] = useState<FileProblem | null>(null);
  // A file the browser cannot draw is still sent: the search says whether it can read it.
  const [unshownUrl, setUnshownUrl] = useState<string | null>(null);
  // The stream whose first frame has arrived: capturing before that would give an empty picture.
  const [playingStream, setPlayingStream] = useState<MediaStream | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const pickerRef = useRef<HTMLInputElement>(null);
  const phoneCameraRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!selfie) return;
    return () => URL.revokeObjectURL(selfie.previewUrl);
  }, [selfie]);

  const { fail } = camera;
  const liveStream = camera.state.kind === 'live' ? camera.state.stream : null;
  const attachStream = useCallback(
    (video: HTMLVideoElement | null) => {
      videoRef.current = video;
      if (!video || !liveStream) return;
      if (video.srcObject !== liveStream) video.srcObject = liveStream;
      video.play()?.catch((error: unknown) => {
        // A newer load interrupted this play request: the preview still starts.
        if (error instanceof DOMException && error.name === 'AbortError') return;
        fail('unavailable');
      });
    },
    [liveStream, fail],
  );

  function accept(blob: Blob, mirrored: boolean): void {
    camera.stop();
    setFileProblem(null);
    onRetake?.();
    setSelfie({ blob, previewUrl: URL.createObjectURL(blob), mirrored });
  }

  async function handleFile(event: ChangeEvent<HTMLInputElement>): Promise<void> {
    const file = event.target.files?.[0];
    const fromCamera = event.target === phoneCameraRef.current;
    // Cleared so that picking the same file again still fires a change.
    event.target.value = '';
    if (!file) return;
    const small = await fileToJpeg(file);
    // A browser that cannot resize the picture sends it as it is, if the API can read it.
    if (!small && !SELFIE_TYPES.some((type) => type === file.type)) return setFileProblem('type');
    const blob = small ?? file;
    if (blob.size > SELFIE_MAX_BYTES) return setFileProblem('size');
    accept(blob, fromCamera);
  }

  async function capture(): Promise<void> {
    const video = videoRef.current;
    if (!video) return;
    const blob = await frameToJpeg(video);
    if (blob) accept(blob, true);
    else fail('unavailable');
  }

  function openPhoneCamera(): void {
    onSource?.('camera');
    phoneCameraRef.current?.click();
  }

  function openCamera(): void {
    setFileProblem(null);
    // Without a live camera API, the click goes straight to the phone's camera app.
    if (!isCameraSupported()) return openPhoneCamera();
    onSource?.('camera');
    void camera.start();
  }

  function openPicker(): void {
    onSource?.('file');
    pickerRef.current?.click();
  }

  function retake(): void {
    setSelfie(null);
    onRetake?.();
  }

  const cameraProblem = camera.state.kind === 'failed' ? camera.state.problem : null;
  const shownProblem = fileProblem
    ? FILE_PROBLEMS[fileProblem]
    : rejection
      ? SELFIE_REJECTIONS[rejection]
      : (problem ?? (cameraProblem ? CAMERA_PROBLEMS[cameraProblem] : null));
  const isLive = camera.state.kind === 'live';

  return (
    <div className={cn('flex flex-1 flex-col gap-stack', className)}>
      {/* The picture is positioned inside, so the box never changes size when it arrives. */}
      <div
        data-stage
        className="relative flex min-h-64 flex-1 items-center justify-center overflow-hidden rounded-surface bg-stage text-stage-foreground"
      >
        {selfie && selfie.previewUrl !== unshownUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- a local object URL
          <img
            src={selfie.previewUrl}
            alt="Your selfie"
            onError={() => setUnshownUrl(selfie.previewUrl)}
            className={cn('absolute inset-0 size-full object-contain', selfie.mirrored && '-scale-x-100')}
          />
        ) : null}
        {selfie && selfie.previewUrl === unshownUrl ? (
          <p className="p-gutter text-center">This photo cannot be shown here.</p>
        ) : null}
        {!selfie && isLive ? (
          <video
            ref={attachStream}
            autoPlay
            muted
            playsInline
            aria-label="Camera preview"
            onPlaying={() => setPlayingStream(liveStream)}
            className="absolute inset-0 size-full -scale-x-100 object-cover"
          />
        ) : null}
        {!selfie && camera.state.kind !== 'failed' ? (
          <div
            aria-hidden="true"
            // Sits above the middle, clear of the tip at the bottom.
            className="pointer-events-none absolute mb-14 aspect-3/4 h-2/3 max-w-4/5 rounded-capture border-4 border-capture-ring"
          />
        ) : null}
        {camera.state.kind === 'starting' ? <Spinner className="absolute size-10" /> : null}
        {!selfie && camera.state.kind === 'failed' ? (
          <CameraOffIcon aria-hidden="true" className="size-12 text-stage-muted-foreground" />
        ) : null}
        {!selfie && camera.state.kind !== 'failed' ? (
          <p className="absolute inset-x-4 bottom-3 rounded-box bg-stage px-3 py-1 text-center">
            Face the light. Only you in the frame.
          </p>
        ) : null}
      </div>

      {retryInSeconds !== null ? (
        <Alert variant="warning">
          <ClockIcon aria-hidden="true" />
          <AlertTitle>Many people are searching right now</AlertTitle>
          <AlertDescription>
            Keep this open. We will try again in {retryInSeconds} seconds.
          </AlertDescription>
        </Alert>
      ) : shownProblem ? (
        <Alert variant="destructive">
          <TriangleAlertIcon aria-hidden="true" />
          <AlertTitle>{shownProblem.title}</AlertTitle>
          <AlertDescription>{shownProblem.advice}</AlertDescription>
        </Alert>
      ) : null}

      <p className="text-muted-foreground">Your selfie is used for this search and is not saved.</p>

      <div className="sticky bottom-0 flex flex-col gap-2 bg-background pt-1 pb-[max(var(--page-gutter),env(safe-area-inset-bottom))]">
        {selfie ? (
          <>
            {rejection ? null : (
              <Button size="lg" disabled={isSearching} onClick={() => onSubmit(selfie.blob)}>
                {isSearching ? <Spinner data-icon="inline-start" /> : null}
                {isSearching ? 'Searching' : 'Find my photos'}
              </Button>
            )}
            {isSearching && onCancel ? (
              <Button variant="outline" onClick={onCancel}>
                Cancel
              </Button>
            ) : (
              <Button
                size={rejection ? 'lg' : 'default'}
                variant={rejection ? 'default' : 'outline'}
                disabled={isSearching}
                onClick={retake}
              >
                Retake selfie
              </Button>
            )}
          </>
        ) : (
          <>
            {isLive ? (
              <Button
                size="lg"
                disabled={playingStream !== liveStream}
                onClick={() => void capture()}
              >
                <CameraIcon aria-hidden="true" data-icon="inline-start" />
                Capture
              </Button>
            ) : cameraProblem ? (
              <Button size="lg" onClick={openPhoneCamera}>
                <CameraIcon aria-hidden="true" data-icon="inline-start" />
                Use phone camera
              </Button>
            ) : (
              <Button size="lg" disabled={camera.state.kind === 'starting'} onClick={openCamera}>
                <CameraIcon aria-hidden="true" data-icon="inline-start" />
                {camera.state.kind === 'starting' ? 'Starting camera' : 'Take selfie'}
              </Button>
            )}
            <Button variant="outline" onClick={openPicker}>
              <ImageIcon aria-hidden="true" data-icon="inline-start" />
              Choose a photo instead
            </Button>
          </>
        )}
      </div>

      <input
        ref={pickerRef}
        type="file"
        accept="image/*"
        onChange={(event) => void handleFile(event)}
        aria-label="Choose a photo"
        hidden
      />
      <input
        ref={phoneCameraRef}
        type="file"
        accept="image/*"
        capture="user"
        onChange={(event) => void handleFile(event)}
        aria-label="Take a photo with the phone camera"
        hidden
      />
    </div>
  );
}
