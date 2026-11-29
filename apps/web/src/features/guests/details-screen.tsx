'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowLeftIcon, ClockIcon, TriangleAlertIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { type FormEvent, useEffect, useState } from 'react';

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button, buttonVariants } from '@/components/ui/button';
import { Field, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Screen, ScreenActions, ScreenBody, Steps } from '@/components/ui/screen';
import { Skeleton } from '@/components/ui/skeleton';
import { Spinner } from '@/components/ui/spinner';
import { guestKeys } from '@/features/events/api';
import { useGuestEvent } from '@/features/events/event-context';
import {
  enterEvent,
  forgetPhotos,
  giveConsent,
  type GuestSession,
  useSession,
  zipStorageKey,
} from '@/features/guests/api';
import { ConsentField } from '@/features/guests/consent-field';
import { isValidPhone } from '@/features/guests/phone';
import { guestRoutes } from '@/features/guests/routes';
import { ApiError, isApiError } from '@/lib/api/client';
import { writeStored } from '@/lib/browser-storage';

function problemText(error: unknown): { title: string; advice: string } {
  if (isApiError(error, 422, 'consent_outdated')) {
    return {
      title: 'The consent text has changed',
      advice: 'Read it, tick it again if you agree, and continue.',
    };
  }
  return {
    title: 'That did not go through',
    advice: error instanceof ApiError ? error.message : 'Try again.',
  };
}

export function DetailsScreen() {
  const { slug, event } = useGuestEvent();
  const { data: session, isPending } = useSession(slug);
  const routes = guestRoutes(slug);
  const router = useRouter();
  const client = useQueryClient();
  const params = useSearchParams();
  const wantsAll = params.get('next') === 'all';
  const expired = params.get('expired') === '1';
  const canBrowse = event.browse_public || Boolean(session?.unlocked);

  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [consented, setConsented] = useState(false);
  const [showErrors, setShowErrors] = useState(false);

  const nameError = name.trim() ? null : 'Enter your name.';
  const phoneError = isValidPhone(phone) ? null : 'Enter a phone number with 7 to 15 digits.';

  function proceed(next: GuestSession): void {
    if (next.consented && !wantsAll) router.push(routes.selfie);
    else router.push(routes.photos(wantsAll || (!next.consented && canBrowse) ? 'all' : 'mine'));
  }

  const submit = useMutation({
    mutationFn: async (): Promise<GuestSession> => {
      const version = consented ? event.consent_version : null;
      if (session) {
        return version ? giveConsent(slug, version) : session;
      }
      return enterEvent(slug, { name: name.trim(), phone, consent_version: version });
    },
    onSuccess: (next) => {
      if (!session) {
        // A new session may be a different guest on the same phone.
        forgetPhotos(client, slug);
        writeStored(zipStorageKey(slug), null);
      }
      client.setQueryData(guestKeys.session(slug), next);
      proceed(next);
    },
    onError: (error) => {
      if (isApiError(error, 422, 'consent_outdated')) {
        setConsented(false);
        void client.invalidateQueries({ queryKey: guestKeys.event(slug) });
      }
      if (isApiError(error, 401)) client.setQueryData(guestKeys.session(slug), null);
      if (isApiError(error, 404)) {
        void client.invalidateQueries({ queryKey: guestKeys.event(slug) });
      }
    },
  });

  // Someone who has already agreed has nothing to fill in here.
  const alreadyDone = Boolean(session?.consented) && !submit.isSuccess && !submit.isPending;
  useEffect(() => {
    if (!alreadyDone) return;
    const to = guestRoutes(slug);
    router.replace(wantsAll ? to.photos('all') : to.selfie);
  }, [alreadyDone, wantsAll, router, slug]);

  function handleSubmit(formEvent: FormEvent): void {
    formEvent.preventDefault();
    if (!session && (nameError || phoneError)) {
      setShowErrors(true);
      return;
    }
    submit.mutate();
  }

  const phoneRejected = isApiError(submit.error, 422, 'invalid_phone');
  const phoneProblem = phoneRejected
    ? 'That does not look like a phone number.'
    : showErrors
      ? phoneError
      : null;
  const problem = submit.error && !phoneRejected ? problemText(submit.error) : null;

  return (
    <Screen>
      <form noValidate onSubmit={handleSubmit} className="flex flex-1 flex-col">
        <ScreenBody>
          <div className="flex items-end gap-4">
            <Link
              href={routes.landing}
              aria-label="Back"
              className={buttonVariants({ variant: 'ghost', size: 'icon' })}
            >
              <ArrowLeftIcon aria-hidden="true" />
            </Link>
            <Steps step={1} total={3} />
          </div>
          {expired && !session ? (
            <Alert variant="warning">
              <ClockIcon aria-hidden="true" />
              <AlertTitle>Your visit has ended</AlertTitle>
              <AlertDescription>Enter your details again to see your photos.</AlertDescription>
            </Alert>
          ) : null}
          {isPending ? (
            <>
              <Skeleton className="h-9 w-48" />
              <Skeleton className="h-control w-full" />
              <Skeleton className="h-control w-full" />
              <Skeleton className="h-16 w-full" />
            </>
          ) : (
            <>
              <h1 className="text-2xl font-extrabold">
                {session ? 'Search by face' : 'Your details'}
              </h1>
              <p className="text-muted-foreground">
                {session
                  ? 'Agree to face matching to find the photos you are in.'
                  : 'So the photographer knows who searched.'}
              </p>
              <FieldGroup>
                {session ? null : (
                  <>
                    <Field data-invalid={showErrors && Boolean(nameError)}>
                      <FieldLabel htmlFor="name">Name</FieldLabel>
                      <Input
                        id="name"
                        name="name"
                        autoComplete="name"
                        maxLength={100}
                        value={name}
                        aria-invalid={showErrors && Boolean(nameError)}
                        onChange={(change) => setName(change.target.value)}
                      />
                      {showErrors && nameError ? <FieldError>{nameError}</FieldError> : null}
                    </Field>
                    <Field data-invalid={Boolean(phoneProblem)}>
                      <FieldLabel htmlFor="phone">Phone number</FieldLabel>
                      <Input
                        id="phone"
                        name="phone"
                        type="tel"
                        inputMode="tel"
                        autoComplete="tel"
                        maxLength={32}
                        value={phone}
                        aria-invalid={Boolean(phoneProblem)}
                        onChange={(change) => {
                          setPhone(change.target.value);
                          if (phoneRejected) submit.reset();
                        }}
                      />
                      {phoneProblem ? <FieldError>{phoneProblem}</FieldError> : null}
                    </Field>
                  </>
                )}
                <ConsentField checked={consented} onCheckedChange={setConsented} />
              </FieldGroup>
            </>
          )}
          {problem ? (
            <Alert variant="destructive">
              <TriangleAlertIcon aria-hidden="true" />
              <AlertTitle>{problem.title}</AlertTitle>
              <AlertDescription>{problem.advice}</AlertDescription>
            </Alert>
          ) : null}
        </ScreenBody>
        <ScreenActions>
          <Button type="submit" size="lg" disabled={isPending || submit.isPending}>
            {submit.isPending ? <Spinner data-icon="inline-start" /> : null}
            {session && !consented ? 'Continue without searching' : 'Continue'}
          </Button>
        </ScreenActions>
      </form>
    </Screen>
  );
}
