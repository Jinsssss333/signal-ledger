import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Signal Ledger · Research with receipts",
  description: "An auditable financial research sandbox. NSE prices, linked sources and paper portfolios.",
};
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
