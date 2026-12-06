/** @type {import('next').NextConfig} */
export default {
  // Standalone output for the Docker image; Vercel builds ignore it.
  output: process.env.VERCEL ? undefined : "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  // Demo mode reads this file at runtime (lib/demo.ts); make sure serverless bundles carry it.
  outputFileTracingIncludes: { "/**": ["./demo/snapshot.json"] },
};
