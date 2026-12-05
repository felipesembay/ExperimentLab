import { Suspense } from "react";
import { Overview } from "@/components/workspace/overview";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <Overview />
    </Suspense>
  );
}
