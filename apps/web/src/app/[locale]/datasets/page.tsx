import { Suspense } from "react";
import { DataCatalog } from "@/components/workspace/datasets";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <DataCatalog />
    </Suspense>
  );
}
