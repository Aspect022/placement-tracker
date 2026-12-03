import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Lint runs separately; keep builds independent of ESLint.
  eslint: { ignoreDuringBuilds: true },
  poweredByHeader: false,
  // The dev badge sits on top of the phone navigation bar.
  devIndicators: false,
  async headers() {
    return [
      {
        // Placement data stays behind login and is never indexed.
        source: "/:path*",
        headers: [
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
