import { redirect } from "next/navigation";

export default function RootPage() {
  // The authenticated app lives under the (app) route group; the dashboard
  // layout guards access and bounces unauthenticated visitors to /login.
  redirect("/dashboard");
}
