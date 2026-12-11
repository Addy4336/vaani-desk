import { ComingSoon } from "@/components/coming-soon";

export default function Page() {
  return <ComingSoon title="Calls" milestone="M11" body="Every call your agent answers will be listed here with its transcript, languages spoken and outcome. New and failed calls stay highlighted until you open them." columns={["When", "Caller", "Languages", "Outcome"]} />;
}
