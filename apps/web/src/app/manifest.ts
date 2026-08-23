import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    background_color: "#f3f3ed",
    description:
      "Evaluate support automation with held-out synthetic tickets and visible human-review boundaries.",
    display: "standalone",
    icons: [
      {
        sizes: "192x192",
        src: "/brand/replygauge-icon-192.png",
        type: "image/png",
      },
      {
        sizes: "512x512",
        src: "/brand/replygauge-icon-512.png",
        type: "image/png",
      },
    ],
    name: "ReplyGauge",
    short_name: "ReplyGauge",
    start_url: "/",
    theme_color: "#0c6347",
  };
}
