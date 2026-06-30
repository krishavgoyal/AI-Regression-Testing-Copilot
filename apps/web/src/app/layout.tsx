import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: {
    default: "AI Regression Testing Copilot",
    template: "%s · Regression Copilot",
  },
  description:
    "Autonomous AI-powered website regression testing. The copilot crawls every page, tests every feature, and delivers a professional report — no manual effort.",
  applicationName: "AI Regression Testing Copilot",
  openGraph: {
    title: "AI Regression Testing Copilot",
    description: "Test any website automatically and get a professional report.",
    type: "website",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="font-sans antialiased">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
