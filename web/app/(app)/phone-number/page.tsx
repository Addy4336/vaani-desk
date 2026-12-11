import { ComingSoon } from "@/components/coming-soon";

export default function Page() {
  return <ComingSoon title="Phone number" milestone="M12" body="A real Indian number that rings your agent. The free plan will include 3 calls of up to 3 minutes on a shared demo number. Until then, test in the browser for free." columns={["Number", "Agent", "Calls left"]} />;
}
