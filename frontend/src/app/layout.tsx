import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { Toaster } from "react-hot-toast";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "ClipperAI — YouTube Video to Viral Shorts",
  description:
    "Ubah video YouTube panjang menjadi short-form content viral secara otomatis dengan AI. Transkripsi, analisis, potong, dan download klip TikTok/Reels/Shorts.",
  keywords: [
    "clipper ai",
    "youtube clips",
    "short form content",
    "tiktok clips",
    "reels maker",
    "video ai",
    "auto clipper",
  ],
  openGraph: {
    title: "ClipperAI — YouTube Video to Viral Shorts",
    description: "AI-powered YouTube video clipper",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="id" className="dark">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className={`${inter.className} bg-animated min-h-screen`}>
        <Toaster
          position="top-right"
          toastOptions={{
            style: {
              background: "rgba(15, 15, 26, 0.95)",
              color: "#f1f5f9",
              border: "1px solid rgba(255,255,255,0.1)",
              backdropFilter: "blur(20px)",
              borderRadius: "12px",
            },
            success: {
              iconTheme: {
                primary: "#10b981",
                secondary: "#fff",
              },
            },
            error: {
              iconTheme: {
                primary: "#ef4444",
                secondary: "#fff",
              },
            },
          }}
        />
        {children}
      </body>
    </html>
  );
}
