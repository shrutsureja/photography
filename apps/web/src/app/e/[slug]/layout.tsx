import type { Metadata } from 'next';

import { GuestShell } from '@/features/events/guest-shell';
import { linkPreview } from '@/features/events/link-preview';

export async function generateMetadata({ params }: LayoutProps<'/e/[slug]'>): Promise<Metadata> {
  const { slug } = await params;
  return linkPreview(slug);
}

export default async function EventLayout({ children, params }: LayoutProps<'/e/[slug]'>) {
  const { slug } = await params;
  return <GuestShell slug={slug}>{children}</GuestShell>;
}
