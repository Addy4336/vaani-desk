import type { AgentConfig } from "./agent";

// example: the template's business name as written in each greeting, swapped for the real name on creation.
export type Template = { key: string; label: string; blurb: string; example: Record<"gu" | "hi" | "en", string>; config: Omit<AgentConfig, "id" | "name"> & { name: string } };

const base = { timezone: "Asia/Kolkata" as const };

export const templates: Template[] = [
  {
    key: "lab",
    label: "Diagnostic lab",
    blurb: "Blood tests, home sample collection, report timings.",
    example: { gu: "શાહ પેથોલોજી લેબ", hi: "शाह पैथोलॉजी लैब", en: "Shah Pathology Lab" },
    config: {
      ...base,
      name: "Shah Pathology Lab",
      kind: "Diagnostic lab",
      default_language: "gu",
      voice: "male",
      hours: "Mon to Sat 7:00 to 20:00, Sunday 7:00 to 13:00",
      address: "",
      services: [
        { name: "CBC (complete blood count)", spoken: "સીબીસી બ્લડ ટેસ્ટ", spoken_hi: "सीबीसी ब्लड टेस्ट", price_note: "₹350" },
        { name: "Thyroid profile (T3, T4, TSH)", spoken: "થાઇરોઇડ ટેસ્ટ", spoken_hi: "थायरॉइड टेस्ट", price_note: "₹550" },
        { name: "HbA1c", spoken: "ડાયાબિટીસ ટેસ્ટ (HbA1c)", spoken_hi: "डायबिटीज़ टेस्ट", price_note: "₹450" },
        { name: "Home sample collection", spoken: "ઘરેથી સેમ્પલ", spoken_hi: "घर से सैंपल", price_note: "₹150 extra" },
      ],
      slots: ["07:30", "08:00", "08:30", "09:00", "10:00", "11:00", "17:00", "18:00"],
      faqs: [
        { q: "Do I need to fast for the thyroid test?", a: "No fasting needed for thyroid. For sugar tests, fast 8 to 10 hours." },
        { q: "When will the report come?", a: "Most reports are on WhatsApp the same evening; HbA1c by next morning." },
        { q: "Do you take card or UPI?", a: "Yes, cash, card and UPI are all accepted." },
      ],
      greeting: {
        gu: "નમસ્તે, શાહ પેથોલોજી લેબ માં આપનું સ્વાગત છે. કયો ટેસ્ટ કરાવવો છે?",
        hi: "नमस्ते, शाह पैथोलॉजी लैब में आपका स्वागत है। कौन सा टेस्ट करवाना है?",
        en: "Hello, welcome to Shah Pathology Lab. Which test would you like to book?",
      },
    },
  },
  {
    key: "dental",
    label: "Dental clinic",
    blurb: "Check-ups, cleaning, root canal consults.",
    example: { gu: "ડૉ. શાહ ડેન્ટલ કેર", hi: "डॉ. शाह डेंटल केयर", en: "Dr Shah Dental Care" },
    config: {
      ...base,
      name: "Dr Shah Dental Care",
      kind: "Dental clinic",
      default_language: "gu",
      voice: "female",
      hours: "Mon to Sat 10:00 to 13:30 and 17:00 to 20:30, Sunday closed",
      address: "",
      services: [
        { name: "Dental check-up", spoken: "દાંતની તપાસ", spoken_hi: "दाँतों की जाँच", price_note: "₹300 consultation" },
        { name: "Scaling and cleaning", spoken: "દાંતની સફાઈ", spoken_hi: "दाँतों की सफ़ाई", price_note: "₹1,200" },
        { name: "Root canal consult", spoken: "રૂટ કેનાલ", spoken_hi: "रूट कैनाल", price_note: "From ₹4,500 per tooth" },
        { name: "Tooth filling", spoken: "દાંતમાં ફિલિંગ", spoken_hi: "दाँत में फ़िलिंग", price_note: "From ₹800" },
      ],
      slots: ["10:00", "10:30", "11:00", "12:00", "17:00", "17:30", "18:30", "19:30"],
      faqs: [
        { q: "Is parking available?", a: "Yes, basement parking in Shivalik Plaza." },
        { q: "Do you treat children?", a: "Yes, children from age 4 are seen on weekday evenings." },
      ],
      greeting: {
        gu: "નમસ્તે, ડૉ. શાહ ડેન્ટલ કેર માં આપનું સ્વાગત છે. હું આપની શું મદદ કરી શકું?",
        hi: "नमस्ते, डॉ. शाह डेंटल केयर में आपका स्वागत है। बताइए, आपकी क्या सहायता की जाए?",
        en: "Hello, welcome to Dr Shah Dental Care. How can I help you today?",
      },
    },
  },
  {
    key: "realestate",
    label: "Real-estate office",
    blurb: "Site visits for flats and shops, budget questions.",
    example: { gu: "પટેલ રિયલ્ટી", hi: "पटेल रियल्टी", en: "Patel Realty" },
    config: {
      ...base,
      name: "Patel Realty",
      kind: "Real-estate office",
      default_language: "gu",
      voice: "male",
      hours: "Every day 10:00 to 19:00",
      address: "",
      services: [
        { name: "2 BHK site visit, Gota", spoken: "ગોતામાં ટુ બીએચકે", spoken_hi: "गोता में टू बीएचके", price_note: "From ₹48 lakh" },
        { name: "3 BHK site visit, South Bopal", spoken: "બોપલમાં થ્રી બીએચકે", spoken_hi: "बोपल में थ्री बीएचके", price_note: "From ₹82 lakh" },
        { name: "Commercial shop, SG Highway", spoken: "એસજી હાઇવે પર દુકાન", spoken_hi: "एसजी हाईवे पर दुकान", price_note: "On request" },
      ],
      slots: ["10:30", "11:30", "12:30", "15:00", "16:00", "17:00"],
      faqs: [
        { q: "Is a home loan available?", a: "We help with loans from SBI and HDFC; bring PAN and salary slips." },
        { q: "Is the project RERA registered?", a: "Yes, RERA numbers are shared at the site visit." },
      ],
      greeting: {
        gu: "નમસ્તે, પટેલ રિયલ્ટી માં આપનું સ્વાગત છે. આપ કયા વિસ્તારમાં ઘર શોધો છો?",
        hi: "नमस्ते, पटेल रियल्टी में आपका स्वागत है। आप किस इलाके में घर देख रहे हैं?",
        en: "Hello, welcome to Patel Realty. Which area are you looking for a home in?",
      },
    },
  },
  {
    key: "coaching",
    label: "Coaching class",
    blurb: "Batch enquiries, demo lectures, fee details.",
    example: { gu: "જ્ઞાન એકેડમી", hi: "ज्ञान एकेडमी", en: "Gyan Academy" },
    config: {
      ...base,
      name: "Gyan Academy",
      kind: "Coaching class",
      default_language: "gu",
      voice: "female",
      hours: "Mon to Sat 8:00 to 20:00",
      address: "",
      services: [
        { name: "Class 10 board batch (GSEB)", spoken: "ધોરણ ૧૦ બેચ", spoken_hi: "दसवीं कक्षा बैच", price_note: "₹28,000 per year" },
        { name: "Class 12 Science (JEE/NEET)", spoken: "ધોરણ ૧૨ સાયન્સ", spoken_hi: "बारहवीं साइंस", price_note: "₹55,000 per year" },
        { name: "Free demo lecture", spoken: "ડેમો લેક્ચર", spoken_hi: "डेमो लेक्चर", price_note: "Free" },
      ],
      slots: ["08:00", "11:00", "16:00", "17:30", "19:00"],
      faqs: [
        { q: "Is the medium Gujarati or English?", a: "Both mediums have separate batches." },
        { q: "Can fees be paid in instalments?", a: "Yes, in three instalments." },
      ],
      greeting: {
        gu: "નમસ્તે, જ્ઞાન એકેડમી માં આપનું સ્વાગત છે. કયા ધોરણ માટે પૂછપરછ છે?",
        hi: "नमस्ते, ज्ञान एकेडमी में आपका स्वागत है। किस कक्षा के लिए पूछना है?",
        en: "Hello, welcome to Gyan Academy. Which class are you asking about?",
      },
    },
  },
];

export const blankConfig: Template["config"] = {
  ...base,
  name: "",
  kind: "Business",
  default_language: "gu",
  voice: "female",
  hours: "",
  address: "",
  services: [],
  slots: [],
  faqs: [],
  greeting: {},
};
