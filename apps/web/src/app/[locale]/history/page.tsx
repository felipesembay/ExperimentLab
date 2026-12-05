import { Suspense } from "react";
import { HistoryPage } from "@/components/workspace/history";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <HistoryPage />
    </Suspense>
  );
}
