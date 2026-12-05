import { proxyBackend } from "@/lib/backend-proxy";
export const maxDuration = 30;
async function handler(
  request: Request,
  { params }: { params: Promise<{ path: string[] }> },
) {
  return proxyBackend(request, (await params).path);
}
export {
  handler as GET,
  handler as HEAD,
  handler as POST,
  handler as PUT,
  handler as PATCH,
  handler as DELETE,
  handler as OPTIONS,
};
