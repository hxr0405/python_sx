import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "JobCopilot - AI 求职智能工作台",
  description: "面向 AI 产品方向求职者的个人智能工作台",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
