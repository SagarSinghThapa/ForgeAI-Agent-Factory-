import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ForgeAI — Reviewer Dashboard & Agent Factory",
  description: "Enterprise evaluation and inspection dashboard for autonomous agent factory recruitment submission.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-navy-950 text-slate-100 antialiased selection:bg-marine-500 selection:text-white">
        {children}
      </body>
    </html>
  );
}
