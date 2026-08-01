/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Produces a minimal, self-contained server (.next/standalone) with
  // only the production dependencies actually used -- what
  // frontend/Dockerfile.prod copies into its final image. Irrelevant to
  // `next dev`, which ignores this.
  output: "standalone",
  async rewrites() {
    // Lets the browser call same-origin `/api/v1/...` in dev while Next
    // proxies to the FastAPI backend -- avoids CORS entirely for local dev.
    // In production, set NEXT_PUBLIC_API_URL and the app calls the backend
    // directly instead (see src/lib/api.ts).
    const backend = process.env.BACKEND_ORIGIN || "http://localhost:8000";
    return [{ source: "/api/v1/:path*", destination: `${backend}/api/v1/:path*` }];
  },
};

export default nextConfig;
