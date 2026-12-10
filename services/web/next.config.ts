import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Imagen de Docker pequeña: .next/standalone con server.js (ver Dockerfile)
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
