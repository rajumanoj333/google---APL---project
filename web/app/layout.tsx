import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "AI Cricket Captain Simulator",
  description: "Make tactical decisions live and rank against fellow fans",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
