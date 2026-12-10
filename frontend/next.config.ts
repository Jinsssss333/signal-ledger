import type { NextConfig } from "next";

const apiOrigin = process.env.DESK_API_URL || "http://127.0.0.1:8000";
const config: NextConfig = {
  devIndicators: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiOrigin}/api/:path*` }];
  },
};
export default config;
