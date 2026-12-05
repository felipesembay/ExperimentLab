import { Suspense } from "react";
import { AnalysisPage } from "@/components/workspace/analysis";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <AnalysisPage mode="frequentist" />
    </Suspense>
  );
}
