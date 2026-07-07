import type { Metadata } from "next";
import { Space_Mono, Syne } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/layout/Providers";

const syne = Syne({
  subsets: ["latin"],
  variable: "--font-syne",
  display: "swap",
});

const spaceMono = Space_Mono({
  subsets: ["latin"],
  weight: ["400", "700"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "CrisisRadar — Global Disaster Intelligence",
  description:
    "Real-time disaster intelligence platform with ML-driven severity scoring, escalation forecasting, and geospatial analytics.",
  keywords: ["crisis", "disaster", "intelligence", "real-time", "ML", "geospatial"],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${syne.variable} ${spaceMono.variable}`} suppressHydrationWarning>
      <body className="bg-cr-void text-cr-text antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
