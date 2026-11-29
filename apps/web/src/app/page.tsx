import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from '@/components/ui/empty';

export default function HomePage() {
  return (
    <main className="flex min-h-dvh">
      <Empty>
        <EmptyHeader>
          <EmptyTitle>Open your event link</EmptyTitle>
          <EmptyDescription>
            Use the link or QR code your photographer shared to find your photos.
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    </main>
  );
}
