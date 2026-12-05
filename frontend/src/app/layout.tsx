import type { Metadata } from "next";
import { Geist, Geist_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const plusJakartaSans = Plus_Jakarta_Sans({
  variable: "--font-display",
  subsets: ["latin"],
  weight: ["600", "700", "800"],
});

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "RoundLens — AI Tactical Esports Spectator Companion",
  description:
    "Replay-synchronized, evidence-grounded tactical explanations for competitive rounds between-round buy phases.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${plusJakartaSans.variable} ${geistSans.variable} ${geistMono.variable}`}
    >
      <body className="min-h-screen bg-[#EFEDF8] text-[#24233B] antialiased selection:bg-[#DCD3FF] selection:text-[#24233B]">
        <div className="relative min-h-screen">
          {/* Ambient daylight clay backdrop */}
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
          >
            <div className="absolute -left-32 -top-28 h-[420px] w-[420px] rounded-full bg-[#DDD5FA]/60 blur-3xl" />
            <div className="absolute right-[-10%] top-[18%] h-[360px] w-[360px] rounded-full bg-[#DAE5FF]/55 blur-3xl" />
            <div className="absolute bottom-[-12%] left-[32%] h-[380px] w-[380px] rounded-full bg-[#F9DCE5]/45 blur-3xl" />
          </div>
          {children}
        </div>
      </body>
    </html>
  );
}
