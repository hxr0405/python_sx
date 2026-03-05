"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  BarChart3,
  ClipboardList,
  TrendingUp,
  Settings,
  RefreshCw,
  ClipboardPaste,
  Bot,
} from "lucide-react";
import { JobTable } from "@/components/JobTable";
import { KanbanBoard } from "@/components/KanbanBoard";
import { MarketInsights } from "@/components/MarketInsights";
import { SettingsPanel } from "@/components/SettingsPanel";
import { CrawlModal } from "@/components/CrawlModal";
import { PasteModal } from "@/components/PasteModal";
import { AIChatPanel } from "@/components/AIChatPanel";

type TabKey = "jobs" | "kanban" | "insights" | "settings";

const TABS: { key: TabKey; label: string; icon: React.ReactNode }[] = [
  { key: "jobs", label: "岗位表格", icon: <BarChart3 size={18} /> },
  { key: "kanban", label: "投递看板", icon: <ClipboardList size={18} /> },
  { key: "insights", label: "市场洞察", icon: <TrendingUp size={18} /> },
  { key: "settings", label: "设置", icon: <Settings size={18} /> },
];

export default function Home() {
  const [activeTab, setActiveTab] = useState<TabKey>("jobs");
  const [showCrawlModal, setShowCrawlModal] = useState(false);
  const [showPasteModal, setShowPasteModal] = useState(false);
  const [showAIChat, setShowAIChat] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [aiJob, setAiJob] = useState<import("@/lib/api").Job | null>(null);
  const [aiPrompt, setAiPrompt] = useState<string | null>(null);

  const handleRefresh = () => setRefreshKey((k) => k + 1);

  const handleAskAI = (job?: import("@/lib/api").Job | null, prompt?: string) => {
    setAiJob(job || null);
    setAiPrompt(prompt || null);
    setShowAIChat(true);
  };

  return (
    <div className="min-h-screen bg-[#F5F5F7]">
      {/* Top Navigation Bar - Frosted Glass */}
      <header className="sticky top-0 z-40 frosted-glass border-b border-gray-border">
        <div className="max-w-[1600px] mx-auto px-6 h-14 flex items-center justify-between">
          {/* Left: Logo + Tabs */}
          <div className="flex items-center gap-8">
            <h1 className="text-lg font-semibold tracking-tight">
              <span className="text-primary">Job</span>Copilot
            </h1>
            <nav className="flex items-center gap-1">
              {TABS.map((tab) => (
                <button
                  key={tab.key}
                  onClick={() => setActiveTab(tab.key)}
                  className={`relative px-4 py-2 text-sm font-medium rounded-button flex items-center gap-2 transition-colors ${
                    activeTab === tab.key
                      ? "text-primary"
                      : "text-gray-text hover:text-gray-700 hover:bg-white/60"
                  }`}
                >
                  {tab.icon}
                  {tab.label}
                  {activeTab === tab.key && (
                    <motion.div
                      layoutId="activeTab"
                      className="absolute inset-0 bg-white rounded-button shadow-sm -z-10"
                      transition={{ type: "spring", stiffness: 380, damping: 30 }}
                    />
                  )}
                </button>
              ))}
            </nav>
          </div>

          {/* Right: Action Buttons */}
          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowCrawlModal(true)}
              className="flex items-center gap-2 px-4 py-2 bg-primary text-white text-sm font-medium rounded-button hover:bg-blue-600 transition-colors shadow-sm"
            >
              <RefreshCw size={16} />
              一键采集
            </button>
            <button
              onClick={() => setShowPasteModal(true)}
              className="flex items-center gap-2 px-4 py-2 bg-white text-gray-700 text-sm font-medium rounded-button hover:bg-gray-50 transition-colors border border-gray-border"
            >
              <ClipboardPaste size={16} />
              手动粘贴
            </button>
            <button
              onClick={() => setShowAIChat(!showAIChat)}
              className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-button transition-colors border ${
                showAIChat
                  ? "bg-primary text-white border-primary"
                  : "bg-white text-gray-700 border-gray-border hover:bg-gray-50"
              }`}
            >
              <Bot size={16} />
              Ask AI
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-[1600px] mx-auto px-6 py-6">
        <AnimatePresence mode="wait">
          <motion.div
            key={activeTab}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2 }}
          >
            {activeTab === "jobs" && <JobTable key={refreshKey} onAskAI={handleAskAI} />}
            {activeTab === "kanban" && <KanbanBoard key={refreshKey} />}
            {activeTab === "insights" && <MarketInsights key={refreshKey} />}
            {activeTab === "settings" && <SettingsPanel />}
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Modals */}
      {showCrawlModal && (
        <CrawlModal
          onClose={() => setShowCrawlModal(false)}
          onComplete={handleRefresh}
        />
      )}
      {showPasteModal && (
        <PasteModal onClose={() => setShowPasteModal(false)} onComplete={handleRefresh} />
      )}

      {/* AI Chat Panel */}
      <AnimatePresence>
        {showAIChat && (
          <AIChatPanel
            onClose={() => {
              setShowAIChat(false);
              setAiJob(null);
              setAiPrompt(null);
            }}
            currentJob={aiJob}
            initialPrompt={aiPrompt}
          />
        )}
      </AnimatePresence>
    </div>
  );
}
