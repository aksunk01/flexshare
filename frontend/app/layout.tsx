import type { Metadata } from "next";
import { Providers } from "@/components/providers";
import { DevSwitcher } from "@/components/dev-switcher";
import { Nav } from "@/components/nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "FlexShare",
  description: "Peer-to-peer campus dining balance marketplace",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <DevSwitcher />
          <Nav />
          <main className="mx-auto max-w-3xl px-4 py-6">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
