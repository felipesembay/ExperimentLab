import {
  ActivityIcon,
  LayoutDashboardIcon,
  DatabaseIcon,
  FlaskConicalIcon,
  CalculatorIcon,
  HistoryIcon,
  BookOpenIcon,
  SettingsIcon,
  type LucideIcon,
} from "lucide-react";

import type { Messages } from "next-intl";

export type NavKey = keyof Messages["Nav"] & string;

export interface NavItem {
  /** Message key under `Nav`. */
  key: Exclude<NavKey, `group${string}`>;
  /** Locale-less path; next-intl's Link adds the locale prefix. */
  href: `/${string}`;
  icon: LucideIcon;
  /** Key of the parent item for breadcrumb trails. */
  parent?: NavItem["key"];
}

export interface NavGroup {
  key: Extract<NavKey, `group${string}`>;
  items: readonly NavItem[];
}

/**
 * Only implemented routes appear here (ADR-0001: no empty pages). Later tasks
 * (T2.15–T2.18) add their pages and entries together.
 */
export const NAV_GROUPS: readonly NavGroup[] = [
  {
    key: "groupPlatform",
    items: [
      { key: "overview", href: "/", icon: LayoutDashboardIcon },
      { key: "datasets", href: "/datasets", icon: DatabaseIcon },
      { key: "designer", href: "/experiments", icon: FlaskConicalIcon },
      { key: "power", href: "/power", icon: CalculatorIcon },
      { key: "quality", href: "/quality", icon: ActivityIcon },
      { key: "analysis", href: "/analysis", icon: CalculatorIcon },
      { key: "simulation", href: "/simulation", icon: FlaskConicalIcon },
      { key: "history", href: "/history", icon: HistoryIcon },
      { key: "documentation", href: "/documentation", icon: BookOpenIcon },
      { key: "settings", href: "/settings", icon: SettingsIcon },
      { key: "status", href: "/status", icon: ActivityIcon },
    ],
  },
];

export const NAV_ITEMS: readonly NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

function matches(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

/** The most specific navigation item for a locale-less pathname, if any. */
export function activeNavItem(
  pathname: string,
  items: readonly NavItem[] = NAV_ITEMS,
): NavItem | undefined {
  return items
    .filter((item) => matches(pathname, item.href))
    .sort((a, b) => b.href.length - a.href.length)[0];
}

/** Breadcrumb trail (root first) built from the active item's parent chain. */
export function breadcrumbTrail(
  pathname: string,
  items: readonly NavItem[] = NAV_ITEMS,
): NavItem[] {
  const trail: NavItem[] = [];
  const seen = new Set<string>();
  let current = activeNavItem(pathname, items);
  while (current && !seen.has(current.key)) {
    seen.add(current.key);
    trail.unshift(current);
    const parentKey: string | undefined = current.parent;
    current = items.find((item) => item.key === parentKey);
  }
  return trail;
}
