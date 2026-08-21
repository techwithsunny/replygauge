import type { Page } from "@playwright/test";

export async function measureReflow(page: Page) {
  return page.evaluate(() => ({
    offenders: Array.from(document.body.querySelectorAll<HTMLElement>("*"))
      .map((element) => {
        const bounds = element.getBoundingClientRect();
        return {
          className: String(element.className),
          right: Math.round(bounds.right),
          tagName: element.tagName,
          width: Math.round(bounds.width),
        };
      })
      .filter((element) => element.right > window.innerWidth + 1 && element.width > 0)
      .slice(0, 12),
    scrollWidth: document.documentElement.scrollWidth,
    viewportWidth: window.innerWidth,
  }));
}
