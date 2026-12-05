import { Suspense } from "react";
import { DatasetExplorer } from "@/components/workspace/datasets";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <DatasetExplorer />
    </Suspense>
  );
}
