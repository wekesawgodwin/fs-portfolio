import type { Metadata } from "next";
import "./globals.css";
import "./projects.css";
import "./blog.css";

export const metadata: Metadata = {
  title: "Machine Learning Engineer Portfolio",
  description:
    "Software engineering foundations, machine learning projects, and practical intelligent systems.",
  other: {
    "codex-preview": "development",
  },
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
