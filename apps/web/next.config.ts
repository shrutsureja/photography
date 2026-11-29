import type { NextConfig } from 'next';
import { PHASE_DEVELOPMENT_SERVER } from 'next/constants';

const DEFAULT_API_PROXY_URL = 'http://localhost:8000';

export default function config(phase: string): NextConfig {
  const isDev = phase === PHASE_DEVELOPMENT_SERVER;
  const apiUrl = process.env.API_PROXY_URL || DEFAULT_API_PROXY_URL;

  return {
    output: 'standalone',
    // The app is self-contained: without this Next may pick a parent folder as the root.
    outputFileTracingRoot: __dirname,
    turbopack: { root: __dirname },
    // `*.dev.tsx` routes (the /design page) exist only in `next dev`; production never builds them.
    pageExtensions: isDev ? ['dev.tsx', 'tsx', 'ts'] : ['tsx', 'ts'],
    // Photos arrive as presigned URLs; the image optimizer must not proxy or cache them.
    images: { unoptimized: true },
    poweredByHeader: false,
    // `next dev` would otherwise write an AGENTS.md here; the repo's CLAUDE.md and rules cover agents.
    agentRules: false,
    // In production the reverse proxy routes /api; Next only does it for local development.
    async rewrites() {
      return isDev ? [{ source: '/api/:path*', destination: `${apiUrl}/api/:path*` }] : [];
    },
  };
}
