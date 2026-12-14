import type { TestCallProps } from "@/components/test-call-panel";

// Screenshot fixture for ?demo=1 only. Not a recorded call.
export const demoCall: Pick<TestCallProps, "state" | "seconds" | "transcript" | "booking"> = {
  state: "live",
  seconds: 102,
  transcript: [
    { role: "agent", lang: "gu", text: "નમસ્તે, શાહ પેથોલોજી લેબ માં આપનું સ્વાગત છે. કયો ટેસ્ટ કરાવવો છે?" },
    { role: "you", lang: "hi", text: "मुझे कल सुबह थायराइड टेस्ट करवाना है।" },
    { role: "agent", lang: "hi", text: "ज़रूर। कल सुबह 8 बजे खाली है। आपका नाम?" },
    { role: "you", lang: "en", text: "Aditya. Yes, 8 is fine." },
    { role: "agent", lang: "en", text: "Booked: thyroid profile, Saturday 8:00 AM, for Aditya." },
  ],
  booking: { name: "Aditya", service: "Thyroid profile", when: "Sat 12 Dec, 8:00 AM" },
};
