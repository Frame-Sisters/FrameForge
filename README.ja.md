# FrameForge

<p align="center">
  <a href="https://github.com/Frame-Sisters/FrameForge/releases/latest/download/FrameForge-Setup.exe"><img src=".github/download-ja.png" width="340" alt="FrameForge Windows版をダウンロード"></a>
</p>

<p align="center"><b>無料です。上のボタンを押すとインストーラーがすぐにダウンロードされます。</b> バージョン 1.0.1 · Windows 10（1809 以降）または 11、64ビット · インストーラーは約 12MB で、残りはインストール中にダウンロードします。</p>

<p align="center"><sub><a href="https://github.com/Frame-Sisters/FrameForge/issues/new/choose">不具合の報告</a> · FrameForge の左下にある<b>エラー情報をコピー</b>ボタンを押すと、貼り付ける内容がコピーされます。</sub></p>

> **青い「Windows によって PC が保護されました」という画面が出ることがあります。** インストーラーにコード署名がないためです。**詳細情報**を押してから**実行**を押してください。

> **スマート アプリ コントロールがオンの場合、Windows 11 がインストーラーをブロックすることがあります。** コード署名がないためで、アプリ単位の例外は設定できません。インストールするには PC 全体でオフにする必要があります: Windows セキュリティ > アプリとブラウザー コントロール > スマート アプリ コントロール。すべてのアプリに対する保護が弱くなるので、オフにするかはご自身で判断してください。最近の Windows 更新では再インストールせずにオンに戻せますが、戻せない PC もあります（[Microsoft の説明](https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003)）。

[English](README.md) · [한국어](README.ko.md) · **日本語** · [Español](README.es.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md)

![Frame Sisters の三姉妹](program/manual/img/sisters.png)

絵を集めるところから LoRA の承認までを 1 つの画面で行う Windows 用プログラムです。初めて LoRA を学習させる方のために作りました。

1. **収集** YouTube、pixiv、Danbooru、または自分のフォルダーから
2. **下処理** 余白を切り取り、長い絵を分割
3. **一次選別**
4. **タグ付け**
5. **最終選別**
6. **学習** Anima、Illustrious、SDXL、Pony
7. **比較と承認** 承認した LoRA は ComfyUI の一覧に出ます

同梱: キャラクターのランキングを見る **Frame Search**（インストール時に外せます）、ComfyUI で使う描画ノード **Frame Brush**。

![絵師一覧（最初の画面）](program/manual/img/ja/shot-home.webp)

*絵師一覧（最初の画面）*

![学習の進行バーとサンプル画像（例の画面）](program/manual/img/ja/shot-s6-run.webp)

*学習の進行バーとサンプル画像（例の画面）*

![比較と承認（例の画面）](program/manual/img/ja/shot-s7.webp)

*比較と承認（例の画面）*

## Frame Search

最近よく描かれているキャラクターを順位で見せるプログラムです。

![Frame Search の順位の画面（例の画面）](program/manual/img/ja/shot-fs.webp)

- Danbooru や pixiv の順位を期間ごとに見る
- 気に入ったキャラクターは **Danbooruから収集** を押すと、FrameForge にタグがそのまま入る

インストール時に外せます。スタートメニューの **Frame Search** から開きます。

## Frame Brush

ComfyUI の中で、タグを欄に分けて書き、LoRA を重ね、絵を出すノード一式です。ComfyUI を使っている方は気軽に試してみてください。

![ComfyUI の Frame Brush (4in1)](program/manual/img/ja/shot-brush.webp)

- **Brush プロンプト**: ポジティブとネガティブのタグを欄に分けて書く
- **Brush LoRA**: 複数の LoRA を強さを決めて重ねる
- **Brush 画像**: 描く。シードとサイズも指定
- **Brush XY 実験室**: 設定を変えながら表で比較
- **Brush 韓国語**: 韓国語で書いた場面を英語の文に変える

インストーラーで **ComfyUI 用 FrameForge ノード** をオンにし、ComfyUI を再起動して、テンプレート **Frame Brush (4in1)** を開きます。ソースコードから使う場合は、`program\ComfyUI-FrameForge` フォルダを ComfyUI の `custom_nodes` にコピーしても使えます（モデルは自動では入りません）。

**Brush 韓国語** には翻訳モデルが別に必要です（標準は約 5.2GB）。初めて押すと、取得するファイルと入れるフォルダを教えてくれます。

## 必要な環境

- Windows 10（1809 以降）または 11、64ビット
- 学習と品質スコアには NVIDIA のグラフィックカード（試したのは RTX 5080 16GB です。8GB と 12GB の設定はありますが、実際のカードでは試していません）
- 保存容量: 本体 約 3.3GB、LoRA 学習に約 13GB 追加、品質スコアに約 1.4GB 追加（インストール中は空きが約 8GB 必要）、他のベースモデルは 1 つにつき約 7GB

## インストール

1. `FrameForge-Setup.exe` を実行します。インストール前に、何がなぜ、どれくらい入るかが表示されます。インストーラーは English、한국어、日本語、Español、简体中文、繁體中文 に対応しています。
2. 必要な構成（学習、品質スコア、ComfyUI ノード）を選びます。ノードを使う場合は先に ComfyUI をインストールしてください。
3. インストールが途中で止まったら、スタートメニューの「FrameForge セットアップ（再実行）」を選びます。

インストーラーを使わない場合: `powershell -ExecutionPolicy Bypass -File program\installer\setup.ps1 -Train`

アンインストールはスタートメニューの「FrameForge のアンインストール」で行います。アンインストールしても絵、学習データ、LoRA はフォルダーに残ります。

## 説明書

インストール先の [`manual/index.html`](program/manual/index.html) をダブルクリックすると、インターネットなしで開きます。インストールから最初の LoRA まで順に案内します。上部で言語を選びます（English、한국어、日本語、Español、简体中文、繁體中文）。スクリーンショットも選んだ言語に変わります。おすすめ値の根拠、メモリ設定、ファイルの場所は最後の章「上級者向け」を開いてください。

## ライセンス

MIT、Copyright (c) 2026 Bissu（[LICENSE](LICENSE)）。ダウンロードするモデルとツールはそれぞれの条件に従います（[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）。Anima モデルと、それで作った LoRA は非商用です。

ダウンロードする絵の権利、各サイトの利用規約、各モデルのライセンスを守るのは利用者の責任です。
