import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Video Extract Tool",
  description: "Tải video/âm thanh từ URL",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
