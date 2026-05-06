import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "Captain's Call · AI Cricket Simulator",
  description: "Real-time tactical decisions over by over. Score against the captain. Climb the Tactical IQ leaderboard.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen relative">{children}</body>
    </html>
  );
}
