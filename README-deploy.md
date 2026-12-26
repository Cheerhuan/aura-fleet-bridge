# AURA // FLEET BRIDGE — GitHub Pages 三步上線（15 分鐘）

> 部署的是純前端展示版（`index.html`，含 40Hz 心流音場與互動節點 UI）。
> `bridge_server.py` 為本機真實模型對接伺服器，僅本機執行，不隨 Pages 部署。

## 步驟
1. 在 GitHub 建立公開 repo（建議名稱 `aura-fleet-bridge`），將本資料夾的
   `index.html`、`.nojekyll`、`.github/workflows/deploy-pages.yml` 推上 `main`。
2. repo Settings → Pages → Build and deployment → Source 選 **GitHub Actions**。
3. Actions 頁面確認 `deploy-pages.yml` 綠燈，開啟
   `https://<你的帳號>.github.io/aura-fleet-bridge/` 完成 v2 公開展示版。

## 本機真實模型艦橋（選配）
```
python3 bridge_server.py
# 開啟 http://localhost:8787 — 對接本機 check_models.py / delegate.py 免費模型並行推理
```

## 錄影與發佈
- 依 `launch-kit.md` 的 15 秒 IG Reels 分鏡錄製公開展示版畫面。
- 部署連結＋Reels 一起發 Threads，48 小時收集真實案例（見 launch-kit SOP）。
