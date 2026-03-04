"""快速诊断：抓取实习僧真实页面，分析 HTML 结构"""
import requests
from bs4 import BeautifulSoup

url = "https://www.shixiseng.com/interns?keyword=AI&page=1&type=intern"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"}

print("[1] Fetching shixiseng.com ...")
try:
    resp = requests.get(url, headers=headers, timeout=15, verify=False)
    print(f"    Status: {resp.status_code}, Length: {len(resp.text)}")
except Exception as e:
    print(f"    FAILED: {e}")
    exit(1)

soup = BeautifulSoup(resp.text, "lxml")

# Find intern detail links
links = []
for a in soup.find_all("a", href=True):
    h = a.get("href", "")
    if "/intern/" in h:
        links.append((a.get_text(strip=True)[:40], h))

print(f"[2] Found {len(links)} intern links")
for t, h in links[:8]:
    print(f"    {t} -> {h}")

# Find relevant CSS classes
classes = set()
for tag in soup.find_all(True, class_=True):
    for c in tag.get("class", []):
        cl = c.lower()
        if any(k in cl for k in ["job", "intern", "position", "company", "salary", "money"]):
            classes.add(c)
print(f"[3] Relevant CSS classes: {sorted(classes)}")

# Try common card selectors
selectors = [
    ".intern-wrap", ".job-list", ".intern-item",
    ".job-pannel-one", ".position-list", ".search-result",
    ".intern-detail__job", "[class*=intern]",
]
for sel in selectors:
    found = soup.select(sel)
    if found:
        print(f"[4] Selector '{sel}' -> {len(found)} elements")
        # Show first element's children classes
        first = found[0]
        child_classes = []
        for ch in first.find_all(True, class_=True):
            child_classes.extend(ch.get("class", []))
        print(f"    Child classes: {child_classes[:15]}")

# Save raw HTML for manual inspection
with open("data/debug_shixiseng.html", "w", encoding="utf-8") as f:
    f.write(resp.text)
print("[5] Saved HTML to data/debug_shixiseng.html")

# Also test Boss zhipin
print("\n[6] Fetching zhipin.com ...")
try:
    resp2 = requests.get(
        "https://www.zhipin.com/web/geek/job?query=AI&city=100010000",
        headers=headers, timeout=15
    )
    print(f"    Status: {resp2.status_code}, Length: {len(resp2.text)}")
    soup2 = BeautifulSoup(resp2.text, "lxml")
    cards = soup2.select(".job-card-wrapper")
    print(f"    job-card-wrapper: {len(cards)}")
    all_classes2 = set()
    for tag in soup2.find_all(True, class_=True):
        for c in tag.get("class", []):
            if "job" in c.lower():
                all_classes2.add(c)
    print(f"    Job classes: {sorted(all_classes2)[:15]}")
    with open("data/debug_boss.html", "w", encoding="utf-8") as f:
        f.write(resp2.text)
    print("    Saved HTML to data/debug_boss.html")
except Exception as e:
    print(f"    FAILED: {e}")
