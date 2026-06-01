import type { Metadata } from "next";
import "./globals.css";
import Sidebar from "./components/Sidebar";

export const metadata: Metadata = {
  title: "Self-Healing Code Reviewer",
  description: "Autonomous Pull Request AI reviews with human-in-the-loop self-healing fixes",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <Sidebar />
        <main className="main-layout">{children}</main>
      </body>
    </html>
  );
}
