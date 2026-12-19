import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "EchoSEO — SEO, AEO, GEO & WCAG 2.2 Intelligence Platform",
  description:
    "Unified SEO, Answer Engine Optimization, Generative Engine Optimization, WCAG 2.2 accessibility, and Google Search Console + GA4 telemetry.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
