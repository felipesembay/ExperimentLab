import { Suspense } from "react";
import { PowerAnalysis } from "@/components/workspace/power";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <PowerAnalysis />
    </Suspense>
  );
}
