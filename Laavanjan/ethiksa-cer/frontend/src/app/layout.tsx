import type { Metadata } from "next";
import "./globals.css";
import Providers from "./providers";
import ErrorBoundary from "@/components/ErrorBoundary";
import NavBar from "@/components/NavBar";
import AuthGate from "@/components/AuthGate";

export const metadata: Metadata = {
  title: "ethiksa-cer | AI Ethics Code Reviewer",
  description: "AIGAP · Automated pipeline that scans AI system repositories against ethical controls",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <main className="min-h-screen bg-gray-50">
            <NavBar />
            <div className="max-w-[1600px] mx-auto px-6 py-8">
              <AuthGate>
                <ErrorBoundary>{children}</ErrorBoundary>
              </AuthGate>
            </div>
          </main>
        </Providers>
      </body>
    </html>
  );
}
