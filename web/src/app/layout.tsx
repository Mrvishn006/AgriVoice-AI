import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AgriProvider } from "@/context/AgriContext";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "AgriVoice AI — Smart Farming Companion",
  description:
    "Multilingual voice-first farming assistant with offline MobileNetV3 Crop Doctor, live AGMARKNET mandi prices, GPS weather, irrigation, and government schemes.",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: "/icons/icon-192.svg",
    apple: "/icons/icon-512.svg",
  },
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "AgriVoice AI",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#1b5e20" },
    { media: "(prefers-color-scheme: dark)", color: "#0c140e" },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen antialiased selection:bg-emerald-200 selection:text-emerald-950">
        <AgriProvider>
          <AppShell>{children}</AppShell>
        </AgriProvider>
      </body>
    </html>
  );
}
