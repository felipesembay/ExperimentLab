import { Suspense } from "react";
import { Designer } from "@/components/workspace/designer";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <Designer />
    </Suspense>
  );
}
