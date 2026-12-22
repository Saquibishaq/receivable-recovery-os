import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Receivable Recovery OS — Evidence-First Receivables Intelligence",
  description:
    "A high-precision receivables evidence and follow-through workspace for Indian micro and small businesses.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="font-sans antialiased bg-canvas text-ink selection:bg-primary/15 selection:text-ink">
        {children}
      </body>
    </html>
  );
}
