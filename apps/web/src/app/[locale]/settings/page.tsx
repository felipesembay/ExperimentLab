import { Suspense } from "react";
import { SettingsPage } from "@/components/workspace/settings";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <SettingsPage />
    </Suspense>
  );
}
