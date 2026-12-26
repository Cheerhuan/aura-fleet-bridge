# AURA // FLEET BRIDGE

> **零浪費 Token 的多模型視覺艦橋 × 429 自動 Fallback × 現代微光心流音場**

- **Live 公開互動展示版（GitHub Pages）**：`https://cheerhuan.github.io/aura-fleet-bridge/`
- **本機真實免費模型啟動**：`python3 bridge_server.py`（零第三方套件依賴，純 Python 3 標準函式庫）

![AURA FLEET BRIDGE 15s Demo](docs/demo.gif)
<!-- 錄製提示：開啟 index.html 點擊右上「錄影」＋「微光音場」，錄 15 秒派工畫面即可 -->

---

## 為什麼做這個？

半年前嘗試打造多代理協作系統時，最痛的兩個問題是：**付費主模型狂燒 Token**，以及**免費模型動輒 HTTP 429 / 404 中斷**。

**AURA // FLEET BRIDGE** 將高消耗的結構拆解、創意挑刺、深度推理與落地清單，自動分流給多層免費模型節點並行處理，主模型（Orchestrator）只做任務拆解與最終把關（節省 >90% 付費 Token），並用可視化星座 HUD 與 Web Audio API 水晶音場呈現完整派工過程。

---

## 四節點分層路由架構

```text
                       ┌─────────────────────────┐
                       │   ORCHESTRATOR (總管)    │  ← 僅做拆解與最終驗收
                       └───────────┬─────────────┘
          ┌────────────────────────┼────────────────────────┐
          ▼                        ▼                        ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│ 01 結構拆解       │    │ 02 創意挑刺       │    │ 03 深度架構       │
│ nemotron-30b     │◄──►│ glm-5.3-flash    │    │ omni-reasoning   │
│ (Fast Free)      │429 │ (Fast + Fallback)│    │ (Heavy Free)     │
└──────────────────┘    └──────────────────┘    └──────────────────┘
                                   │
                                   ▼
                        ┌──────────────────┐
                        │ 04 落地執行       │
                        │ openclaw / free  │
                        └──────────────────┘
```

- **即時模型探針（`/api/models`）**：透過 `check_models.py`（5 分鐘 TTL 快取＋24h EOL 冷卻）動態將節點綁定至目前真實 `UP` 的免費模型，自動避開已下線或限流端點。
- **真實 429 / 404 自動 Fallback**：若指定模型失敗，`bridge_server.py` 自動切換至同層級存活免費池並回傳 `fallback_from`，前端同步亮起琥珀色接管脈衝。
- **一鍵生成 IG / Threads 分享卡**：點擊右上 `✦ 分享卡` 立即匯出 `1080×1350` 高解析戰報 PNG 與 Threads 配文。

---

## 快速開始

### 1. 純前端展示模式（零設定）
直接開啟 `index.html` 或部署至 GitHub Pages（詳見 [README-deploy.md](./README-deploy.md)），即可體驗 60fps 互動節點面板、429 模擬切換、微光心流音場與分享卡匯出。

### 2. 本機真實免費模型艦橋（macOS / Linux）
```bash
python3 bridge_server.py
# 開啟 http://localhost:8765（同網段手機可掃 http://<MacIP>:8765）
```

### 3. 執行自動化測試
```bash
python3 test_bridge.py
```

---

## 公開案例徵集（48 小時實驗）

如果你也用 `python3 bridge_server.py` 跑起了自己的免費模型艦橋，歡迎截圖分享你的 Token 節省戰報卡（`✦ 分享卡`），一起累積前 3 個真實實戰案例！
