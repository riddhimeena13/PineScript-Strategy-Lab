import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PineScript Strategy Lab",
  description: "Pine Script strategy development, backtesting and paper trading terminal.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
