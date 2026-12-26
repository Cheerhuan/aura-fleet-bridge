# AURA // FLEET BRIDGE — v2 發佈作戰包（Launch Kit）

> 產出日期：2026-12-24 06:00（AI 工匠預製，待使用者 22:00 窗口一鍵執行）
> 目標：把 v1.5 旗艦範例推上公開展示版，累積品牌與前 3 個真實案例。

---

## 1. 本機一行啟動（已驗證：HTTP 200 OK）

```bash
cd ~/.gemini/antigravity/scratch/daily-ai-ideas/projects/aura-fleet-bridge && python3 bridge_server.py
# 開啟 http://localhost:8765 ｜ 手機同網段可掃 http://<你的MacIP>:8765
# 驗證紀錄：2026-12-24 以 PORT=8799 實測 curl 回應 HTTP 200，首頁 HTML 正常回傳
```

`bridge_server.py` 自動對接 Mac 上真實的 `check_models.py` 與 `delegate.py` 免費模型並行推理；無 Python 依賴（純 stdlib），任何 macOS 零安裝可直接跑。

---

## 2. GitHub Pages 公開展示版部署清單（15 分鐘）

1. `git init && git add . && git commit -m "AURA FLEET BRIDGE v1.5"`
2. `gh repo create aura-fleet-bridge --public --source=. --push`
3. `gh api repos/{owner}/aura-fleet-bridge/pages -X POST -f "source[branch]=main" -f "source[path]=/"`
4. 確認 `https://cheerhuan.github.io/aura-fleet-bridge/` 可開啟
5. **GitHub Pages 展示版注意**：公開版以「演示模式」運行（節點模擬推理 + 40Hz 音場 + 互動面板全可用），真實接橋請引導訪客用第 1 節的一行指令在本機跑 — 這本身就是「開源一行啟動」的賣點敘事。
6. README.md 開頭放：一句話定位 + 15 秒 GIF + `python3 bridge_server.py` 啟動碼。

---

## 3. 15 秒 IG Reels / Threads 分鏡腳本（純淨畫面版）

| 秒數 | 畫面 | 螢幕字幕（繁中） |
| --- | --- | --- |
| 0–3s | 深黑畫面 → 艦橋 HUD 淡入，圓圈節點依序亮起 | 「我讓 5 個免費 AI 代理，同時幫我開發。」 |
| 3–7s | 底部輸入任務 → 派工，各節點分工進度環轉動 | 「零 Token 浪費：429 自動 Fallback，模型掛了自動接管。」 |
| 7–11s | 點擊任一節點 → 玻璃檢查面板彈出，看到該模型產出 | 「每個代理做了什麼，一鍵看光。」 |
| 11–15s | 拉近音場波形（40Hz 心流音場）→ 收 logo | 「邊跑任務邊進心流。一行指令，開源免費。」 |

- 配樂：直接錄內建的 40Hz 合成音場（零版權問題，本身即是賣點）。
- 文案第一句鉤子：「AI 團隊狂燒 Token 的痛，我用一座艦橋解決了。」
- 發佈時段：22:00–23:00（使用者既有窗口）；Threads 同步發 1 張節點面板截圖 + 一行啟動指令。

---

## 4. 發佈後 48 小時回饋收集（累積「前 3 個真實案例」）

- Reels / Threads 留言統一回覆：「想跑真實版？一行指令 →（貼上第 1 節指令）」
- 收集 3 位實際跑起 `bridge_server.py` 的訪客截圖 → 作為 v2.1 的「真實案例牆」素材
- 若有訪客反饋視覺/互動建議 → 回填 `pipeline.md` v2 區塊再迭代
