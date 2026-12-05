import { ActivityIcon } from "lucide-react";
import { describe, expect, it } from "vitest";

import { NAV_ITEMS, activeNavItem, breadcrumbTrail, type NavItem } from "./navigation";

// Synthetic hierarchy (keys reuse the typed "status" key; only hrefs matter here).
const items = [
  { key: "status", href: "/", icon: ActivityIcon },
  { key: "status", href: "/experiments", icon: ActivityIcon },
] as const satisfies readonly NavItem[];

describe("navigation model", () => {
  it("only lists routes that exist (no empty pages)", () => {
    expect(NAV_ITEMS.map((i) => i.href)).toEqual([
      "/",
      "/datasets",
      "/experiments",
      "/power",
      "/quality",
      "/analysis",
      "/simulation",
      "/history",
      "/documentation",
      "/settings",
      "/status",
    ]);
  });

  it("matches the root only exactly", () => {
    expect(activeNavItem("/", items)?.href).toBe("/");
    expect(activeNavItem("/unknown", items)).toBeUndefined();
  });

  it("prefers the most specific prefix on segment boundaries", () => {
    expect(activeNavItem("/experiments/123", items)?.href).toBe("/experiments");
    expect(activeNavItem("/experimentsX", items)).toBeUndefined();
  });

  it("builds the trail from the parent chain and stops on cycles", () => {
    const child: NavItem = { key: "status", href: "/a/b", icon: ActivityIcon };
    expect(breadcrumbTrail("/a/b", [child]).map((i) => i.href)).toEqual(["/a/b"]);
    const selfParent: NavItem = { ...child, parent: "status" };
    expect(breadcrumbTrail("/a/b", [selfParent])).toHaveLength(1);
    expect(breadcrumbTrail("/nowhere")).toEqual([]);
  });
});
