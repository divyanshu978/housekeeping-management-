import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "StayOps | Housekeeping",
  description: "Daily room operations for StayOps hotel staff.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
