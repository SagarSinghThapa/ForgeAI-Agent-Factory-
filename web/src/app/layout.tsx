import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ForgeAI — Agent Factory Workspace",
  description: "Conversational agent factory, evidence-backed evaluation workspace, and reviewer inspector.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      {/* Uses documented offline-safe system font fallback stacks defined in globals.css so airgapped builds never fail fetching external Google Fonts. */}
      <body
        suppressHydrationWarning
        className="min-h-screen bg-[#131318] font-sans text-[#F5F5F7] antialiased selection:bg-[#5940FF] selection:text-white"
      >
        {children}
      </body>
    </html>
  );
}
