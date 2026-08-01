import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "AI Based Malware Detection",
    short_name: "AI Malware Detection",
    description:
      "AI-Powered Malware Detection & Threat Intelligence Platform — static analysis, YARA matching, and ML-based family classification.",
    start_url: "/",
    display: "standalone",
    background_color: "#0B0F19",
    theme_color: "#0B0F19",
    icons: [
      {
        src: "/icon.svg",
        sizes: "any",
        type: "image/svg+xml",
      },
    ],
  };
}
