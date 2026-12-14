import type { Metadata } from "next";
import { Anek_Latin, Mukta, Mukta_Vaani } from "next/font/google";
import Script from "next/script";
import { ThemeProvider } from "next-themes";
import { Toaster } from "@/components/ui/sonner";
import "./globals.css";

const anek = Anek_Latin({ variable: "--font-anek", subsets: ["latin"], axes: ["wdth"] });
const muktaVaani = Mukta_Vaani({ variable: "--font-body", subsets: ["gujarati", "latin"], weight: ["400", "500", "600", "700"] });
const mukta = Mukta({ variable: "--font-deva", subsets: ["devanagari"], weight: ["400", "600"] });

export const metadata: Metadata = {
  title: { default: "VaaniDesk · AI receptionist in Gujarati, Hindi and English", template: "%s · VaaniDesk" },
  description: "Build a phone receptionist for your Ahmedabad business and talk to it in the browser.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" suppressHydrationWarning className={`${anek.variable} ${muktaVaani.variable} ${mukta.variable} h-full antialiased`}>
      <head>
        {/* interface language chosen in lib/i18n.ts, applied before paint */}
        <Script id="ui-lang" strategy="beforeInteractive">{`try{if(localStorage.getItem("vd-ui-lang")==="gu")document.documentElement.lang="gu"}catch(e){}`}</Script>
      </head>
      <body className="min-h-full flex flex-col">
        <ThemeProvider attribute="class" defaultTheme="light" enableSystem>
          {children}
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  );
}
