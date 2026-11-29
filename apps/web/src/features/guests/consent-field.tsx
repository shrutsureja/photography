import { Checkbox } from '@/components/ui/checkbox';
import { Field, FieldContent, FieldDescription, FieldLabel } from '@/components/ui/field';

/**
 * The wording the guest agrees to. The API versions it (`consent_version`): change this text only
 * together with that version (docs/features/events-sharing.md).
 */
export const CONSENT_TEXT =
  "I agree that my selfie is used to find my face in this event's photos. The selfie is not saved.";

export function ConsentField({
  checked,
  onCheckedChange,
}: {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
}) {
  return (
    <Field orientation="horizontal" className="py-2">
      <Checkbox id="consent" checked={checked} onCheckedChange={onCheckedChange} />
      <FieldContent>
        <FieldLabel htmlFor="consent" className="text-body font-normal">
          {CONSENT_TEXT}
        </FieldLabel>
        <FieldDescription>
          Without this you can still enter, but you cannot search by face.
        </FieldDescription>
      </FieldContent>
    </Field>
  );
}
