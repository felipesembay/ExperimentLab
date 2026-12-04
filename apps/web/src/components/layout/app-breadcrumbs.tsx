"use client";

import { useTranslations } from "next-intl";
import { Fragment } from "react";

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Link, usePathname } from "@/i18n/navigation";
import { breadcrumbTrail } from "@/lib/navigation";

export function AppBreadcrumbs() {
  const t = useTranslations();
  const trail = breadcrumbTrail(usePathname());
  if (trail.length === 0) return null;

  return (
    <Breadcrumb aria-label={t("Shell.breadcrumbLabel")}>
      <BreadcrumbList>
        {trail.map((item, index) => {
          const label = t(`Nav.${item.key}`);
          const isLast = index === trail.length - 1;
          return (
            <Fragment key={item.key}>
              {index > 0 && <BreadcrumbSeparator />}
              <BreadcrumbItem>
                {isLast ? (
                  <BreadcrumbPage>{label}</BreadcrumbPage>
                ) : (
                  <BreadcrumbLink asChild>
                    <Link href={item.href}>{label}</Link>
                  </BreadcrumbLink>
                )}
              </BreadcrumbItem>
            </Fragment>
          );
        })}
      </BreadcrumbList>
    </Breadcrumb>
  );
}
