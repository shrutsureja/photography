'use client';

import { CircleCheckIcon, ClockIcon, InfoIcon, OctagonXIcon, TriangleAlertIcon } from 'lucide-react';
import { toast } from 'sonner';

import { Block, Row, Section, State } from '@/app/design/_components/layout';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty';
import { Field, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Progress, ProgressLabel, ProgressValue } from '@/components/ui/progress';
import { Separator } from '@/components/ui/separator';
import { Steps } from '@/components/ui/screen';
import { Skeleton } from '@/components/ui/skeleton';
import { Spinner } from '@/components/ui/spinner';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';

const ALERTS = [
  { variant: 'default', icon: InfoIcon, title: 'Private folders are hidden', body: 'Enter the code to see them.' },
  { variant: 'success', icon: CircleCheckIcon, title: 'Upload finished', body: '412 photos are processing.' },
  { variant: 'warning', icon: TriangleAlertIcon, title: 'Open in your browser', body: 'Downloads can fail inside chat apps.' },
  { variant: 'destructive', icon: OctagonXIcon, title: '9 photos failed', body: 'Retry them from the list.' },
] as const;

const FOLDERS = [
  { name: 'Haldi', access: 'Public', photos: '412', selected: false },
  { name: 'Ceremony', access: 'Public', photos: '1,486', selected: true },
  { name: 'Family', access: 'Private', photos: '118', selected: false },
] as const;

function Messages() {
  return (
    <>
      <Block title="Badge">
        <Row>
          <Badge>Published</Badge>
          <Badge variant="secondary">Draft</Badge>
          <Badge variant="success">
            <CircleCheckIcon aria-hidden="true" />
            Ready
          </Badge>
          <Badge variant="warning">
            <ClockIcon aria-hidden="true" />
            Processing
          </Badge>
          <Badge variant="destructive">
            <OctagonXIcon aria-hidden="true" />
            Failed
          </Badge>
          <Badge variant="outline">Private</Badge>
        </Row>
      </Block>
      <Block title="Alert">
        {ALERTS.map(({ variant, icon: Icon, title, body }) => (
          <Alert key={variant} variant={variant}>
            <Icon aria-hidden="true" />
            <AlertTitle>{title}</AlertTitle>
            <AlertDescription>{body}</AlertDescription>
          </Alert>
        ))}
      </Block>
      <Block title="Toast">
        <Row>
          <Button variant="outline" onClick={() => toast.success('Link copied')}>
            Success
          </Button>
          <Button variant="outline" onClick={() => toast.warning('Still processing')}>
            Warning
          </Button>
          <Button
            variant="outline"
            onClick={() => toast.error('Download failed', { description: 'Try again.' })}
          >
            Error
          </Button>
          <Button variant="outline" onClick={() => toast.loading('Preparing', { duration: 3000 })}>
            Loading
          </Button>
        </Row>
      </Block>
    </>
  );
}

function Dialogs() {
  return (
    <Block title="Dialog (bottom sheet on phones)">
      <Dialog>
        <DialogTrigger render={<Button variant="outline" className="self-start" />}>
          Enter unlock code
        </DialogTrigger>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Unlock private photos</DialogTitle>
            <DialogDescription>The couple can give you the 8 character code.</DialogDescription>
          </DialogHeader>
          <Field>
            <FieldLabel htmlFor="design-code">Code</FieldLabel>
            <Input id="design-code" autoComplete="off" />
          </Field>
          <DialogFooter>
            <DialogClose render={<Button variant="ghost" />}>Cancel</DialogClose>
            <Button>Unlock</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Block>
  );
}

function Loading() {
  return (
    <>
      <Block title="Progress">
        <Progress value={64}>
          <ProgressLabel>Processing</ProgressLabel>
          <ProgressValue />
        </Progress>
        <Progress value={100}>
          <ProgressLabel>Complete</ProgressLabel>
          <ProgressValue />
        </Progress>
        <Progress value={null} aria-label="Waiting to start" />
      </Block>
      <Block title="Skeleton and spinner">
        <Row>
          <State name="skeleton">
            <div className="flex w-48 flex-col gap-2">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-24 w-full rounded-tile" />
            </div>
          </State>
          <State name="spinner">
            <Spinner />
          </State>
        </Row>
      </Block>
    </>
  );
}

function Containers() {
  return (
    <>
      <Block title="Card">
        <Card className="max-w-sm">
          <CardHeader>
            <CardTitle>Meera &amp; Kabir</CardTitle>
            <CardDescription>1 December 2026</CardDescription>
          </CardHeader>
          <CardContent>3,248 photos in 5 folders.</CardContent>
          <CardFooter>
            <Button size="sm">Upload photos</Button>
            <Button size="sm" variant="outline">
              Copy link
            </Button>
          </CardFooter>
        </Card>
      </Block>
      <Block title="Table">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Folder</TableHead>
              <TableHead>Access</TableHead>
              <TableHead className="text-right">Photos</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {FOLDERS.map((folder) => (
              <TableRow key={folder.name} data-state={folder.selected ? 'selected' : undefined}>
                <TableCell>{folder.name}</TableCell>
                <TableCell>{folder.access}</TableCell>
                <TableCell className="text-right tabular-nums">{folder.photos}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Block>
      <Block title="Empty and separator">
        <Empty className="border">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <InfoIcon aria-hidden="true" />
            </EmptyMedia>
            <EmptyTitle>No folders yet</EmptyTitle>
            <EmptyDescription>Make a folder, then upload photos into it.</EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Button>New folder</Button>
          </EmptyContent>
        </Empty>
        <Separator />
      </Block>
    </>
  );
}

export function FeedbackSection() {
  return (
    <Section title="Feedback and containers">
      <Messages />
      <Dialogs />
      <Loading />
      <Containers />
      <Block title="Steps">
        <div className="flex max-w-sm flex-col gap-stack">
          <Steps step={1} total={3} />
          <Steps step={3} total={3} />
        </div>
      </Block>
    </Section>
  );
}
