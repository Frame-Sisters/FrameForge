# FrameForge

<p align="center">
  <a href="https://github.com/Frame-Sisters/FrameForge/releases/latest/download/FrameForge-Setup.exe"><img src=".github/download-zh-Hans.png" width="340" alt="下载 FrameForge Windows 版"></a>
</p>

<p align="center"><b>免费。点击上面的按钮即可直接下载安装程序。</b> 版本 1.0.0 · Windows 10（1809 及以上）或 11，64 位 · 安装程序约 12MB，其余内容在安装过程中下载。</p>

<p align="center"><sub><a href="https://github.com/Frame-Sisters/FrameForge/issues/new/choose">反馈问题</a> · 点击 FrameForge 左下角的<b>复制错误信息</b>按钮，即可复制需要粘贴的内容。</sub></p>

> **可能会出现蓝色的“Windows 已保护你的电脑”窗口。** 这是因为安装程序没有代码签名。请点击**更多信息**，再点击**仍要运行**。

> **如果开启了智能应用控制，Windows 11 可能会阻止安装程序**，因为它没有代码签名，而且无法只为某一个应用设置例外。要安装就必须在整台电脑上关闭它：Windows 安全中心 > 应用和浏览器控制 > 智能应用控制。这会降低对所有应用的防护，是否关闭由你决定。较新的 Windows 更新允许不重装系统就重新开启，但部分电脑做不到（[Microsoft 说明](https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003)）。

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Español](README.es.md) · **简体中文** · [繁體中文](README.zh-Hant.md)

![Frame Sisters 三姐妹](program/manual/img/sisters.png)

一个 Windows 程序，在一个窗口里完成从采集图片到确认 LoRA 的全过程。为第一次训练 LoRA 的人而做。

1. **采集** 从 YouTube、pixiv、Danbooru 或自己的文件夹
2. **修整** 裁掉边框，拆分长图
3. **初选**
4. **打标**
5. **终选**
6. **训练** Anima、Illustrious、SDXL、Pony
7. **对比与确认** 确认后的 LoRA 会出现在 ComfyUI 中

另外附带：查看角色排行的 **Frame Search**（安装时可以不选），以及在 ComfyUI 中使用的绘图节点 **Frame Brush**。

![画师列表（首个画面）](program/manual/img/zh-Hans/shot-home.webp)

*画师列表（首个画面）*

![训练：进度条与样图（示例数据）](program/manual/img/zh-Hans/shot-s6-run.webp)

*训练：进度条与样图（示例数据）*

![对比与确认（示例数据）](program/manual/img/zh-Hans/shot-s7.webp)

*对比与确认（示例数据）*

## Frame Search

用排名显示最近很多人在画的角色的程序。

![Frame Search 的排名界面（示例画面）](program/manual/img/zh-Hans/shot-fs.webp)

- 按时间段查看 Danbooru 或 pixiv 的排名
- 在喜欢的角色上点 **从Danbooru收集**，标签会直接填进 FrameForge

安装时可以不选。从开始菜单的 **Frame Search** 打开。

## Frame Brush

在 ComfyUI 里分栏写标签、叠加 LoRA、出图的一组节点。用 ComfyUI 的朋友，欢迎直接试用。

![ComfyUI 中的 Frame Brush (4in1)](program/manual/img/zh-Hans/shot-brush.webp)

- **Brush 提示词**: 正向和反向标签分栏填写
- **Brush LoRA**: 叠加多个 LoRA 并设定强度
- **Brush 图像**: 绘制，设定种子和尺寸
- **Brush XY 实验场**: 改变设置，用表格对比
- **Brush 韩语**: 把用韩语写的场景转成英语句子

在安装程序里勾选 **用于 ComfyUI 的 FrameForge 节点**，重启 ComfyUI，打开模板 **Frame Brush (4in1)** 即可。如果用源代码，也可以把 `program\ComfyUI-FrameForge` 文件夹复制到 ComfyUI 的 `custom_nodes`（这样不会下载模型）。

**Brush 韩语** 需要另外的翻译模型（默认约 5.2GB）。第一次点击时会告诉你要下载的文件和放置的文件夹。

## 系统要求

- Windows 10（1809 及以上）或 11，64 位
- 训练和质量评分需要 NVIDIA 显卡（已在 RTX 5080 16GB 上测试；虽有 8GB 和 12GB 的设置，但尚未在相应显卡上实测）
- 磁盘空间：本体约 3.3GB，LoRA 训练另需约 13GB，质量评分另需约 1.4GB（安装期间需约 8GB 可用空间），其他基础模型每个约 7GB

## 安装

1. 运行 `FrameForge-Setup.exe`。安装前会显示要安装什么、为什么以及大小。安装程序支持 English、한국어、日本語、Español、简体中文、繁體中文。
2. 选择需要的组件（训练、质量评分、ComfyUI 节点）。如需节点，请先安装 ComfyUI。
3. 如果安装中断，请在开始菜单中选择“FrameForge 安装（重新运行）”。

不使用安装程序时： `powershell -ExecutionPolicy Bypass -File program\installer\setup.ps1 -Train`

卸载请使用开始菜单中的“卸载 FrameForge”。卸载后，图片、训练数据和 LoRA 仍保留在文件夹中。

## 说明书

双击安装文件夹中的 [`manual/index.html`](program/manual/index.html)，无需联网即可打开。内容从安装一直到第一个 LoRA。在页面上方选择语言（English、한국어、日本語、Español、简体中文、繁體中文），截图也会随之切换。推荐值的依据、内存设置和文件位置，请展开最后一章“进阶内容”。

## 许可证

MIT，Copyright (c) 2026 Bissu（[LICENSE](LICENSE)）。下载的模型和工具各自适用其条款（[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）。Anima 模型以及用它制作的 LoRA 仅限非商业用途。

尊重所下载图片的权利、各网站的条款和各模型的许可证，是使用者自己的责任。
