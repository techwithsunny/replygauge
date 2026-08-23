import type { MetadataRoute } from "next";

import { siteUrl } from "../lib/seo";

const publicRoutes = [
  "/",
  "/sample",
  "/methodology",
  "/privacy",
  "/security",
  "/acceptable-use",
  "/status",
] as const;

export default function sitemap(): MetadataRoute.Sitemap {
  return publicRoutes.map((path) => ({
    changeFrequency: path === "/status" ? "daily" : "monthly",
    priority: path === "/" ? 1 : path === "/sample" ? 0.9 : 0.6,
    url: new URL(path, siteUrl).toString(),
  }));
}
