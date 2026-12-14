import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DocuLens — Buscador Híbrido Normativo (tsvector + pgvector)",
  description:
    "Pipeline ETL idempotente y buscador híbrido RRF en PostgreSQL 16 sobre normativa laboral y digital chilena.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es">
      <body className="min-h-screen bg-canvas text-ink antialiased">
        {children}
      </body>
    </html>
  );
}
