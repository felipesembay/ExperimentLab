"use client";

import { FlaskConicalIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar";
import { Link, usePathname } from "@/i18n/navigation";
import { NAV_GROUPS, activeNavItem } from "@/lib/navigation";

export function AppSidebar() {
  const t = useTranslations();
  const pathname = usePathname();
  const active = activeNavItem(pathname);

  return (
    <Sidebar
      collapsible="icon"
      mobileTitle={t("Shell.sidebarTitle")}
      mobileDescription={t("Shell.sidebarDescription")}
    >
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild>
              <Link href="/">
                <span className="flex size-8 items-center justify-center rounded-md bg-sidebar-primary text-sidebar-primary-foreground">
                  <FlaskConicalIcon aria-hidden="true" className="size-4" />
                </span>
                <span className="grid flex-1 text-left leading-tight">
                  <span className="truncate font-semibold">{t("Shell.brand")}</span>
                  <span className="truncate text-xs text-sidebar-foreground/70">
                    {t("Shell.tagline")}
                  </span>
                </span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        <nav aria-label={t("Shell.sidebarTitle")}>
          {NAV_GROUPS.map((group) => (
            <SidebarGroup key={group.key}>
              <SidebarGroupLabel>{t(`Nav.${group.key}`)}</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {group.items.map((item) => {
                    const isActive = active?.key === item.key;
                    const label = t(`Nav.${item.key}`);
                    return (
                      <SidebarMenuItem key={item.key}>
                        <SidebarMenuButton asChild isActive={isActive} tooltip={label}>
                          <Link
                            href={item.href}
                            aria-current={isActive ? "page" : undefined}
                          >
                            <item.icon aria-hidden="true" />
                            <span>{label}</span>
                          </Link>
                        </SidebarMenuButton>
                      </SidebarMenuItem>
                    );
                  })}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          ))}
        </nav>
      </SidebarContent>
      <SidebarRail label={t("Shell.toggleSidebar")} />
    </Sidebar>
  );
}
