// The browser only talks to this Next.js server. Requests to /api/* are forwarded to the
// FastAPI backend from the server side, so the backend port never has to be public
// (GitHub Codespaces, other machines) and the browser needs no CORS.
const backendUrl = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  transpilePackages: ["three"],
  // Opening the dev server through a Codespaces URL (https://<name>-3000.app.github.dev).
  allowedDevOrigins: ["*.app.github.dev"],
  experimental: {
    // Next.js cuts proxied /api requests at 30 s by default. Reading label photos with AI can take
    // up to 45 s on the backend (label_reader.TIMEOUT_SECONDS), so wait a bit longer than that.
    proxyTimeout: 60_000,
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/:path*` }];
  },
};

export default nextConfig;
