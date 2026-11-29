'use client';

import { TriangleAlertIcon } from 'lucide-react';
import { useRouter, useSearchParams } from 'next/navigation';
import { type FormEvent, useEffect, useState } from 'react';

import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Field, FieldGroup, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Spinner } from '@/components/ui/spinner';
import { errorText } from '@/features/studio-api/errors';
import { safeNextPath, useLogin, useSession } from '@/features/studio-auth/session';
import { ApiError } from '@/lib/api/client';

function loginErrorText(error: Error): string {
  if (error instanceof ApiError && error.code === 'invalid_credentials') {
    return 'Email or password is not right.';
  }
  if (error instanceof ApiError && error.status === 429) {
    return 'Too many tries. Wait 15 minutes, then try again.';
  }
  return errorText(error);
}

export function LoginScreen() {
  const router = useRouter();
  const next = safeNextPath(useSearchParams().get('next'));
  const session = useSession();
  const login = useLogin();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const signedIn = session.data !== undefined && !session.isError;

  useEffect(() => {
    if (signedIn) router.replace(next);
  }, [signedIn, next, router]);

  function submit(event: FormEvent) {
    event.preventDefault();
    login.mutate({ email: email.trim(), password });
  }

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-sm flex-col justify-center p-gutter">
      <form onSubmit={submit} className="flex flex-col gap-section">
        <h1 className="text-2xl font-extrabold">Sign in to your studio</h1>
        <FieldGroup>
          <Field data-invalid={login.isError || undefined}>
            <FieldLabel htmlFor="email">Email</FieldLabel>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              aria-invalid={login.isError || undefined}
            />
          </Field>
          <Field data-invalid={login.isError || undefined}>
            <FieldLabel htmlFor="password">Password</FieldLabel>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              aria-invalid={login.isError || undefined}
            />
          </Field>
        </FieldGroup>
        {login.error ? (
          <Alert variant="destructive">
            <TriangleAlertIcon aria-hidden="true" />
            <AlertDescription>{loginErrorText(login.error)}</AlertDescription>
          </Alert>
        ) : null}
        <Button type="submit" size="lg" disabled={login.isPending || signedIn}>
          {login.isPending ? <Spinner data-icon="inline-start" /> : null}
          {login.isPending ? 'Signing in' : 'Sign in'}
        </Button>
      </form>
    </main>
  );
}
