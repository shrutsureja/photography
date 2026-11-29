'use client';

import { CameraIcon, CameraOffIcon, ImageIcon, TriangleAlertIcon } from 'lucide-react';
import { type ChangeEvent, useCallback, useEffect, useRef, useState } from 'react';

import { frameToJpeg } from '@/components/photo/frame-to-jpeg';
import { type CameraProblem, isCameraSupported, useCamera } from '@/components/photo/use-camera';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { cn } from '@/lib/utils';

/** Matches the API's rejection codes (docs/architecture/api-contract.md). */
export type SelfieRejection =
  | 'no_face'
  | 'multiple_faces'
  | 'face_too_small'
  | 'unreadable'
  | 'consent_required';

export const SELFIE_REJECTIONS: Record<SelfieRejection, { title: string; advice: string }> = {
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
};

/** Limits from docs/features/face-search.md. */
export const SELFIE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const;
export const SELFIE_MAX_BYTES = 10 * 1024 * 1024;

type FileProblem = 'type' | 'size';

const FILE_PROBLEMS: Record<FileProblem, { title: string; advice: string }> = {
  type: SELFIE_REJECTIONS.unreadable,
  size: { title: 'That photo is over 10 MB', advice: 'Pick a smaller photo or take a new selfie.' },
};

const CAMERA_PROBLEMS: Record<CameraProblem, { title: string; advice: string }> = {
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
}

export interface SelfieCaptureProps {
  /** The selfie stays in memory. Send it to the search endpoint and keep no copy. */
  onSubmit: (selfie: Blob) => void;
  isSearching?: boolean;
  /** Why the API refused the last selfie. */
  rejection?: SelfieRejection | null;
  /** Called when the person starts over, so the caller can clear `rejection`. */
  onRetake?: () => void;
  className?: string;
}

export function SelfieCapture({
  onSubmit,
  isSearching = false,
  rejection = null,
  onRetake,
  className,
}: SelfieCaptureProps) {
  const camera = useCamera();
  const [selfie, setSelfie] = useState<Selfie | null>(null);
  const [fileProblem, setFileProblem] = useState<FileProblem | null>(null);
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

  function accept(blob: Blob): void {
    camera.stop();
    setFileProblem(null);
    onRetake?.();
    setSelfie({ blob, previewUrl: URL.createObjectURL(blob) });
  }

  function handleFile(event: ChangeEvent<HTMLInputElement>): void {
    const file = event.target.files?.[0];
    // Cleared so that picking the same file again still fires a change.
    event.target.value = '';
    if (!file) return;
    if (!SELFIE_TYPES.some((type) => type === file.type)) return setFileProblem('type');
    if (file.size > SELFIE_MAX_BYTES) return setFileProblem('size');
    accept(file);
  }

  async function capture(): Promise<void> {
    const video = videoRef.current;
    if (!video) return;
    const blob = await frameToJpeg(video);
    if (blob) accept(blob);
    else fail('unavailable');
  }

  function openCamera(): void {
    setFileProblem(null);
    // Without a live camera API, the click goes straight to the phone's camera app.
    if (isCameraSupported()) void camera.start();
    else phoneCameraRef.current?.click();
  }

  function retake(): void {
    setSelfie(null);
    onRetake?.();
  }

  const cameraProblem = camera.state.kind === 'failed' ? camera.state.problem : null;
  const problem = fileProblem
    ? FILE_PROBLEMS[fileProblem]
    : rejection
      ? SELFIE_REJECTIONS[rejection]
      : cameraProblem
        ? CAMERA_PROBLEMS[cameraProblem]
        : null;
  const isLive = camera.state.kind === 'live';

  return (
    <div className={cn('flex min-h-0 flex-col gap-stack', className)}>
      <div
        data-stage
        className="relative flex aspect-3/4 max-h-[60dvh] w-full items-center justify-center overflow-hidden rounded-surface bg-stage text-stage-foreground"
      >
        {selfie ? (
          // eslint-disable-next-line @next/next/no-img-element -- a local object URL
          <img src={selfie.previewUrl} alt="Your selfie" className="size-full -scale-x-100 object-contain" />
        ) : null}
        {!selfie && isLive ? (
          <video
            ref={attachStream}
            autoPlay
            muted
            playsInline
            aria-label="Camera preview"
            onPlaying={() => setPlayingStream(liveStream)}
            className="size-full -scale-x-100 object-cover"
          />
        ) : null}
        {!selfie && camera.state.kind !== 'failed' ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute aspect-3/4 h-3/4 rounded-capture border-4 border-stage-foreground"
          />
        ) : null}
        {camera.state.kind === 'starting' ? <Spinner className="absolute size-10" /> : null}
        {!selfie && camera.state.kind === 'failed' ? (
          <CameraOffIcon aria-hidden="true" className="size-12 text-stage-muted-foreground" />
        ) : null}
        {!selfie && camera.state.kind !== 'failed' ? (
          <p className="absolute inset-x-4 bottom-3 rounded-control bg-stage px-3 py-1 text-center">
            Face the light. Only you in the frame.
          </p>
        ) : null}
      </div>

      {problem ? (
        <Alert variant="destructive">
          <TriangleAlertIcon aria-hidden="true" />
          <AlertTitle>{problem.title}</AlertTitle>
          <AlertDescription>{problem.advice}</AlertDescription>
        </Alert>
      ) : null}

      <p className="text-muted-foreground">Your selfie is used for this search and is not saved.</p>

      <div className="flex flex-col gap-2">
        {selfie ? (
          <>
            {rejection ? null : (
              <Button size="lg" disabled={isSearching} onClick={() => onSubmit(selfie.blob)}>
                {isSearching ? <Spinner data-icon="inline-start" /> : null}
                {isSearching ? 'Searching' : 'Find my photos'}
              </Button>
            )}
            <Button
              size={rejection ? 'lg' : 'default'}
              variant={rejection ? 'default' : 'outline'}
              disabled={isSearching}
              onClick={retake}
            >
              Retake selfie
            </Button>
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
              <Button size="lg" onClick={() => phoneCameraRef.current?.click()}>
                <CameraIcon aria-hidden="true" data-icon="inline-start" />
                Use phone camera
              </Button>
            ) : (
              <Button size="lg" disabled={camera.state.kind === 'starting'} onClick={openCamera}>
                <CameraIcon aria-hidden="true" data-icon="inline-start" />
                {camera.state.kind === 'starting' ? 'Starting camera' : 'Take selfie'}
              </Button>
            )}
            <Button variant="outline" onClick={() => pickerRef.current?.click()}>
              <ImageIcon aria-hidden="true" data-icon="inline-start" />
              Choose a photo instead
            </Button>
          </>
        )}
      </div>

      <input
        ref={pickerRef}
        type="file"
        accept={SELFIE_TYPES.join(',')}
        onChange={handleFile}
        aria-label="Choose a photo"
        hidden
      />
      <input
        ref={phoneCameraRef}
        type="file"
        accept={SELFIE_TYPES.join(',')}
        capture="user"
        onChange={handleFile}
        aria-label="Take a photo with the phone camera"
        hidden
      />
    </div>
  );
}
