import { Suspense } from "react";
import { SimulationLab } from "@/components/workspace/simulation";
import { LoadingState } from "@/components/feedback/loading-state";
export default function Page() {
  return (
    <Suspense fallback={<LoadingState />}>
      <SimulationLab />
    </Suspense>
  );
}
