# FrameForge

<p align="center">
  <a href="https://github.com/Frame-Sisters/FrameForge/releases/latest/download/FrameForge-Setup.exe"><img src=".github/download-zh-Hant.png" width="340" alt="下載 FrameForge Windows 版"></a>
</p>

<p align="center"><b>免費。按上面的按鈕即可直接下載安裝程式。</b> 版本 1.0.1 · Windows 10（1809 以上）或 11，64 位元 · 安裝程式約 12MB，其餘內容在安裝過程中下載。</p>

<p align="center"><sub><a href="https://github.com/Frame-Sisters/FrameForge/issues/new/choose">回報問題</a> · 按 FrameForge 左下角的<b>複製錯誤資訊</b>按鈕，即可複製需要貼上的內容。</sub></p>

> **可能會出現藍色的「Windows 已保護您的電腦」視窗。** 這是因為安裝程式沒有程式碼簽章。請按**其他資訊**，再按**仍要執行**。

> **如果開啟了智慧型應用程式控制，Windows 11 可能會封鎖安裝程式**，因為它沒有程式碼簽章，而且無法只為單一應用程式設定例外。要安裝就必須在整台電腦上關閉：Windows 安全性 > 應用程式與瀏覽器控制 > 智慧型應用程式控制。這會降低對所有應用程式的防護，是否關閉由您決定。較新的 Windows 更新允許不重灌就重新開啟，但部分電腦無法做到（[Microsoft 說明](https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003)）。

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Español](README.es.md) · [简体中文](README.zh-Hans.md) · **繁體中文**

![Frame Sisters 三姊妹](program/manual/img/sisters.png)

一個 Windows 程式，在一個視窗裡完成從收集圖片到確認 LoRA 的全部流程。為第一次訓練 LoRA 的人而做。

1. **收集** 從 YouTube、pixiv、Danbooru 或自己的資料夾
2. **修整** 裁掉邊框，分割長圖
3. **初選**
4. **打標**
5. **最終篩選**
6. **訓練** Anima、Illustrious、SDXL、Pony
7. **對比與確認** 確認後的 LoRA 會出現在 ComfyUI 中

另外附帶：查看角色排行的 **Frame Search**（安裝時可以不選），以及在 ComfyUI 中使用的繪圖節點 **Frame Brush**。

![繪師列表（第一個畫面）](program/manual/img/zh-Hant/shot-home.webp)

*繪師列表（第一個畫面）*

![訓練：進度列與預覽圖（範例資料）](program/manual/img/zh-Hant/shot-s6-run.webp)

*訓練：進度列與預覽圖（範例資料）*

![對比與確認（範例資料）](program/manual/img/zh-Hant/shot-s7.webp)

*對比與確認（範例資料）*

## Frame Search

用排名顯示最近很多人在畫的角色的程式。

![Frame Search 的排名畫面（範例畫面）](program/manual/img/zh-Hant/shot-fs.webp)

- 依期間查看 Danbooru 或 pixiv 的排名
- 在喜歡的角色上按 **從Danbooru收集**，標籤會直接填入 FrameForge

安裝時可以不選。從開始功能表的 **Frame Search** 開啟。

## Frame Brush

在 ComfyUI 裡分欄寫標籤、疊加 LoRA、出圖的一組節點。用 ComfyUI 的朋友，歡迎直接試用。

![ComfyUI 中的 Frame Brush (4in1)](program/manual/img/zh-Hant/shot-brush.webp)

- **Brush 提示詞**: 正向與反向標籤分欄填寫
- **Brush LoRA**: 疊加多個 LoRA 並設定強度
- **Brush 圖像**: 繪製，設定種子與尺寸
- **Brush XY 實驗場**: 改變設定，用表格比較
- **Brush 韓語**: 把用韓文寫的場景轉成英文句子

在安裝程式裡勾選 **用於 ComfyUI 的 FrameForge 節點**，重新啟動 ComfyUI，開啟範本 **Frame Brush (4in1)** 即可。如果用原始碼，也可以把 `program\ComfyUI-FrameForge` 資料夾複製到 ComfyUI 的 `custom_nodes`（這樣不會下載模型）。

**Brush 韓語** 需要另外的翻譯模型（預設約 5.2GB）。第一次按下時會告訴你要下載的檔案與放置的資料夾。

## 系統需求

- Windows 10（1809 以上）或 11，64 位元
- 訓練與品質評分需要 NVIDIA 顯示卡（已在 RTX 5080 16GB 上測試；雖有 8GB 與 12GB 的設定，但尚未以實際顯示卡測試）
- 磁碟空間：主程式約 3.3GB，LoRA 訓練另需約 13GB，品質評分另需約 1.4GB（安裝期間需約 8GB 可用空間），其他基礎模型每個約 7GB

## 安裝

1. 執行 `FrameForge-Setup.exe`。安裝前會顯示要安裝什麼、為什麼以及大小。安裝程式支援 English、한국어、日本語、Español、简体中文、繁體中文。
2. 選擇需要的元件（訓練、品質評分、ComfyUI 節點）。如需節點，請先安裝 ComfyUI。
3. 如果安裝中斷，請在開始功能表中選擇「FrameForge 安裝（重新執行）」。

不使用安裝程式時： `powershell -ExecutionPolicy Bypass -File program\installer\setup.ps1 -Train`

解除安裝請使用開始功能表中的「解除安裝 FrameForge」。解除安裝後，圖片、訓練資料與 LoRA 仍保留在資料夾中。

## 說明書

按兩下安裝資料夾中的 [`manual/index.html`](program/manual/index.html)，不需網路即可開啟。內容從安裝一直到第一個 LoRA。在頁面上方選擇語言（English、한국어、日本語、Español、简体中文、繁體中文），畫面圖片也會跟著切換。推薦值的依據、記憶體設定與檔案位置，請展開最後一章「進階內容」。

## 授權

MIT，Copyright (c) 2026 Bissu（[LICENSE](LICENSE)）。下載的模型與工具各自適用其條款（[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）。Anima 模型以及用它製作的 LoRA 僅限非商業用途。

尊重所下載圖片的權利、各網站的條款與各模型的授權，是使用者自己的責任。
