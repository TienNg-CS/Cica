// The browser only talks to this Next.js server. Requests to /api/* are forwarded to the
// FastAPI backend from the server side, so the backend port never has to be public
// (GitHub Codespaces, other machines) and the browser needs no CORS.
const backendUrl = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Opening the dev server through a Codespaces URL (https://<name>-3000.app.github.dev).
  allowedDevOrigins: ["*.app.github.dev"],
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/:path*` }];
  },
};

export default nextConfig;
