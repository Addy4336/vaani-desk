import { ComingSoon } from "@/components/coming-soon";

export default function Page() {
  return <ComingSoon title="Bookings" milestone="M11" body="Bookings appear here only after the caller says yes to the read-back. Each one is posted with the service, slot and the call it came from." columns={["Slot", "Name", "Service", "From call"]} />;
}
