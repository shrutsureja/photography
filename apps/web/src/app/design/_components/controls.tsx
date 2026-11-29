'use client';

import { DownloadIcon } from 'lucide-react';

import { Block, Row, Section, State } from '@/app/design/_components/layout';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Spinner } from '@/components/ui/spinner';
import { Switch } from '@/components/ui/switch';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';

/** Classes that freeze a pointer or keyboard state so it can be seen without interacting. */
const FORCED_FOCUS = 'outline-3 outline-offset-2 outline-ring';
const BUTTONS = [
  ['default', 'bg-primary-hover'],
  ['outline', 'bg-accent text-accent-foreground'],
  ['secondary', 'bg-secondary-hover'],
  ['ghost', 'bg-muted'],
  ['destructive', 'bg-destructive-hover'],
  ['link', 'text-primary-hover'],
] as const;

function Buttons() {
  return (
    <Block title="Button">
      {BUTTONS.map(([variant, hover]) => (
        <div key={variant} className="flex flex-col gap-1">
          <p className="text-sm font-semibold">{variant}</p>
          <Row>
            <State name="default">
              <Button variant={variant}>Download</Button>
            </State>
            <State name="hover">
              <Button variant={variant} className={hover}>
                Download
              </Button>
            </State>
            <State name="focus">
              <Button variant={variant} className={FORCED_FOCUS}>
                Download
              </Button>
            </State>
            <State name="disabled">
              <Button variant={variant} disabled>
                Download
              </Button>
            </State>
            <State name="loading">
              <Button variant={variant} disabled>
                <Spinner data-icon="inline-start" />
                Preparing
              </Button>
            </State>
            <State name="error">
              <Button variant={variant} aria-invalid="true">
                Download
              </Button>
            </State>
          </Row>
        </div>
      ))}
      <Row>
        <State name="lg">
          <Button size="lg">Find my photos</Button>
        </State>
        <State name="sm">
          <Button size="sm">Retry</Button>
        </State>
        <State name="with icon">
          <Button>
            <DownloadIcon aria-hidden="true" data-icon="inline-start" />
            Download
          </Button>
        </State>
        <State name="icon">
          <Button size="icon" variant="outline" aria-label="Download">
            <DownloadIcon aria-hidden="true" />
          </Button>
        </State>
        <State name="icon-sm">
          <Button size="icon-sm" variant="ghost" aria-label="Download">
            <DownloadIcon aria-hidden="true" />
          </Button>
        </State>
      </Row>
      <div data-stage className="flex flex-wrap gap-3 rounded-surface bg-stage p-4">
        <Button variant="stage">stage</Button>
        <Button variant="stage-outline">stage-outline</Button>
        <Button variant="stage" disabled>
          <Spinner data-icon="inline-start" />
          loading
        </Button>
      </div>
    </Block>
  );
}

const TEXT_STATES = [
  { name: 'default', props: {} },
  { name: 'hover', props: { className: 'border-foreground' } },
  { name: 'focus', props: { className: FORCED_FOCUS } },
  { name: 'filled', props: { defaultValue: 'Meera' } },
  { name: 'disabled', props: { disabled: true } },
  { name: 'loading', props: { disabled: true, defaultValue: 'Saving…' } },
  { name: 'error', props: { 'aria-invalid': true, defaultValue: '12' } },
] as const;

function TextFields() {
  return (
    <>
      <Block title="Input">
        <div className="grid gap-3 sm:grid-cols-2">
          {TEXT_STATES.map(({ name, props }) => (
            <State key={name} name={name}>
              <Input aria-label={`Input ${name}`} placeholder="Your name" {...props} />
            </State>
          ))}
        </div>
      </Block>
      <Block title="Textarea">
        <div className="grid gap-3 sm:grid-cols-2">
          {TEXT_STATES.map(({ name, props }) => (
            <State key={name} name={name}>
              <Textarea aria-label={`Textarea ${name}`} placeholder="Tell us what is wrong" {...props} />
            </State>
          ))}
        </div>
      </Block>
      <Block title="Field">
        <FieldGroup className="max-w-sm">
          <Field>
            <FieldLabel htmlFor="design-name">Name</FieldLabel>
            <Input id="design-name" autoComplete="name" />
            <FieldDescription>So the photographer knows who searched.</FieldDescription>
          </Field>
          <Field data-invalid>
            <FieldLabel htmlFor="design-phone">Phone number</FieldLabel>
            <Input id="design-phone" type="tel" aria-invalid defaultValue="98" />
            <FieldError>Enter a 10 digit phone number.</FieldError>
          </Field>
          <Field data-disabled>
            <FieldLabel htmlFor="design-disabled">Event link</FieldLabel>
            <Input id="design-disabled" disabled />
          </Field>
        </FieldGroup>
      </Block>
    </>
  );
}

const TOGGLE_STATES = [
  { name: 'off', props: {} },
  { name: 'on', props: { defaultChecked: true } },
  { name: 'focus', props: { className: FORCED_FOCUS } },
  { name: 'disabled', props: { disabled: true } },
  { name: 'saving', props: { disabled: true, defaultChecked: true } },
] as const;

function Toggles() {
  return (
    <>
      <Block title="Checkbox">
        <Row>
          {TOGGLE_STATES.map(({ name, props }) => (
            <State key={name} name={name}>
              <Checkbox aria-label={`Checkbox ${name}`} {...props} />
            </State>
          ))}
          <State name="hover">
            <Checkbox aria-label="Checkbox hover" className="border-primary" />
          </State>
          <State name="error">
            <Checkbox aria-label="Checkbox error" aria-invalid />
          </State>
        </Row>
        <Field orientation="horizontal" className="max-w-sm">
          <Checkbox id="design-consent" />
          <FieldLabel htmlFor="design-consent">I agree to face matching on my selfie.</FieldLabel>
        </Field>
      </Block>
      <Block title="Switch">
        <Row>
          {TOGGLE_STATES.map(({ name, props }) => (
            <State key={name} name={name}>
              <Switch aria-label={`Switch ${name}`} {...props} />
            </State>
          ))}
        </Row>
        <Field orientation="horizontal" className="max-w-sm">
          <Switch id="design-public" defaultChecked />
          <FieldLabel htmlFor="design-public">Public folder</FieldLabel>
        </Field>
      </Block>
    </>
  );
}

function TabSets() {
  return (
    <Block title="Tabs">
      <Tabs defaultValue="mine">
        <TabsList>
          <TabsTrigger value="mine">My photos</TabsTrigger>
          <TabsTrigger value="all">All photos</TabsTrigger>
          <TabsTrigger value="off" disabled>
            Disabled
          </TabsTrigger>
        </TabsList>
        <TabsContent value="mine">37 photos of you.</TabsContent>
        <TabsContent value="all">Everything in the public folders.</TabsContent>
      </Tabs>
      <Tabs defaultValue="photos">
        <TabsList variant="line">
          <TabsTrigger value="photos">Photos</TabsTrigger>
          <TabsTrigger value="stats">Statistics</TabsTrigger>
        </TabsList>
        <TabsContent value="photos">Studio sections use the line variant.</TabsContent>
        <TabsContent value="stats">Funnel and cost.</TabsContent>
      </Tabs>
    </Block>
  );
}

export function ControlsSection() {
  return (
    <Section title="Controls">
      <Buttons />
      <TextFields />
      <Toggles />
      <TabSets />
    </Section>
  );
}
