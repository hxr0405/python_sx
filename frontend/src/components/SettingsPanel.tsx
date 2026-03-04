"use client";

import { useState } from "react";
import { Save, Plus, X } from "lucide-react";

const DEFAULT_KEYWORDS = ["AI产品经理", "AI产品实习", "大模型产品", "数据产品"];
const DEFAULT_CITIES = ["北京", "上海", "深圳", "杭州", "广州"];

export function SettingsPanel() {
  const [keywords, setKeywords] = useState<string[]>(DEFAULT_KEYWORDS);
  const [cities, setCities] = useState<string[]>(DEFAULT_CITIES);
  const [newKeyword, setNewKeyword] = useState("");
  const [newCity, setNewCity] = useState("");
  const [maxPages, setMaxPages] = useState(5);
  const [saved, setSaved] = useState(false);

  const addKeyword = () => {
    if (newKeyword.trim() && !keywords.includes(newKeyword.trim())) {
      setKeywords([...keywords, newKeyword.trim()]);
      setNewKeyword("");
    }
  };

  const addCity = () => {
    if (newCity.trim() && !cities.includes(newCity.trim())) {
      setCities([...cities, newCity.trim()]);
      setNewCity("");
    }
  };

  const handleSave = () => {
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="max-w-3xl space-y-6">
      {/* Keywords */}
      <div className="bg-white rounded-card shadow-card p-6">
        <h3 className="text-sm font-semibold text-gray-900 mb-4">搜索关键词</h3>
        <div className="flex flex-wrap gap-2 mb-3">
          {keywords.map((kw) => (
            <span
              key={kw}
              className="flex items-center gap-1 px-3 py-1.5 bg-blue-50 text-blue-600 text-sm rounded-badge"
            >
              {kw}
              <button
                onClick={() => setKeywords(keywords.filter((k) => k !== kw))}
                className="hover:text-blue-800"
              >
                <X size={12} />
              </button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            value={newKeyword}
            onChange={(e) => setNewKeyword(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && addKeyword()}
            placeholder="添加关键词..."
            className="flex-1 text-sm border border-gray-border rounded-button px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary/20"
          />
          <button
            onClick={addKeyword}
            className="px-3 py-2 bg-primary text-white rounded-button hover:bg-blue-600 transition-colors"
          >
            <Plus size={16} />
          </button>
        </div>
      </div>

      {/* Cities */}
      <div className="bg-white rounded-card shadow-card p-6">
        <h3 className="text-sm font-semibold text-gray-900 mb-4">目标城市</h3>
        <div className="flex flex-wrap gap-2 mb-3">
          {cities.map((city) => (
            <span
              key={city}
              className="flex items-center gap-1 px-3 py-1.5 bg-green-50 text-green-600 text-sm rounded-badge"
            >
              {city}
              <button
                onClick={() => setCities(cities.filter((c) => c !== city))}
                className="hover:text-green-800"
              >
                <X size={12} />
              </button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            value={newCity}
            onChange={(e) => setNewCity(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && addCity()}
            placeholder="添加城市..."
            className="flex-1 text-sm border border-gray-border rounded-button px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary/20"
          />
          <button
            onClick={addCity}
            className="px-3 py-2 bg-primary text-white rounded-button hover:bg-blue-600 transition-colors"
          >
            <Plus size={16} />
          </button>
        </div>
      </div>

      {/* Crawl Settings */}
      <div className="bg-white rounded-card shadow-card p-6">
        <h3 className="text-sm font-semibold text-gray-900 mb-4">采集设置</h3>
        <div className="space-y-4">
          <div>
            <label className="text-xs text-gray-text">每个关键词最多采集页数</label>
            <input
              type="number"
              value={maxPages}
              onChange={(e) => setMaxPages(Number(e.target.value))}
              min={1}
              max={20}
              className="mt-1 w-full text-sm border border-gray-border rounded-button px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
          </div>
          <div className="text-xs text-gray-text">
            <p>· Boss直聘请求间隔：3-8 秒</p>
            <p>· 实习僧请求间隔：2-5 秒</p>
            <p>· 企业官网请求间隔：2-5 秒</p>
            <p>· 单次采集总条数上限：200 条</p>
          </div>
        </div>
      </div>

      {/* Save Button */}
      <button
        onClick={handleSave}
        className="flex items-center gap-2 px-6 py-2.5 bg-primary text-white text-sm font-medium rounded-button hover:bg-blue-600 transition-colors shadow-sm"
      >
        <Save size={16} />
        {saved ? "已保存 ✓" : "保存设置"}
      </button>
    </div>
  );
}
