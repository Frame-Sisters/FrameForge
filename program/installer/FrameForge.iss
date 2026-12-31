; FrameForge installer (Inno Setup 6.3 or newer). Compile the copy that build_public.py made:
;     ISCC.exe out\FrameForge-public\installer\FrameForge.iss
; Only the program's own files are inside. Python, packages and models are downloaded while installing.
#define App "FrameForge"
#define Version "1.0.1"
#if FileExists(AddBackslash(SourcePath) + "..\NOT-CLEAN.txt")
  #error build_public.py found private things in this copy
#endif
#if !FileExists(AddBackslash(SourcePath) + "..\.made-by-build_public")
  #error Compile the copy that build_public.py made, not the program folder itself
#endif
; a copy that was set up or used since holds the person's own things, which the rules below would pack
#define Top AddBackslash(SourcePath) + ".."
#if DirExists(Top + "\artists") || DirExists(Top + "\datasets") || DirExists(Top + "\loras") || DirExists(Top + "\python") || DirExists(Top + "\.venv") || DirExists(Top + "\trainer") || DirExists(Top + "\FrameSearch\data") || FileExists(Top + "\setup.log") || FileExists(Top + "\settings.json")
  #error This copy was set up or used after build_public.py made it. Run build_public.py again and compile the fresh copy
#endif

[Setup]
AppId={{7C1E4B52-3A0F-4C8E-9E57-FF0F4A9B2C11}
AppName={#App}
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\FrameForge
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DisableProgramGroupPage=yes
; nothing is ever closed for the person: a training may be running
CloseApplications=no
RestartApplications=no
DisableDirPage=no
OutputDir=Output
OutputBaseFilename=FrameForge-Setup-{#Version}
SetupIconFile=..\studio\icon.ico
UninstallDisplayIcon={app}\studio\icon.ico
WizardStyle=modern
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
; the downloads that setup.py makes, so that the disk page shows an honest size
ExtraDiskSpaceRequired=3543348019

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ko"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
; not shipped with Inno Setup: unmodified from its official repository, github.com/jrsoftware/issrc, tag is-6_7_3, Files/Languages/Unofficial
Name: "zhHans"; MessagesFile: "ChineseSimplified.isl"
Name: "zhHant"; MessagesFile: "ChineseTraditional.isl"

[LangOptions]
; Inno's own dialog font has no Japanese or Chinese letters on every Windows: these three ship with Windows 10 and 11
ja.DialogFontName=Yu Gothic UI
ja.WelcomeFontName=Yu Gothic UI
zhHans.DialogFontName=Microsoft YaHei UI
zhHans.WelcomeFontName=Microsoft YaHei UI
zhHant.DialogFontName=Microsoft JhengHei UI
zhHant.WelcomeFontName=Microsoft JhengHei UI

[Messages]
; ChineseTraditional.isl predates Inno Setup 6.7, so these would show in English.
zhHant.ArchiveIncorrectPassword=密碼不正確
zhHant.ArchiveIsCorrupted=壓縮檔已損毀
zhHant.ArchiveUnsupportedFormat=不支援此壓縮檔格式
zhHant.ButtonStopExtraction=停止解壓縮 (&S)
zhHant.DownloadingLabel2=正在下載檔案...
zhHant.ErrorDownloading=下載檔案時發生錯誤:
zhHant.ErrorExtracting=解壓縮檔案時發生錯誤:
zhHant.ErrorExtractionAborted=已停止解壓縮
zhHant.ErrorExtractionFailed=解壓縮失敗: %1
zhHant.ExtractingLabel=正在解壓縮檔案...
zhHant.RetryCancelCancel=取消
zhHant.RetryCancelRetry=重試 (&T)
zhHant.RetryCancelSelectAction=請選擇動作
zhHant.SourceVerificationFailed=來源檔案驗證失敗: %1
zhHant.StatusDownloadFiles=正在下載檔案...
zhHant.StopExtraction=您確定要停止解壓縮嗎？
zhHant.VerificationFileHashIncorrect=檔案的雜湊值不正確
zhHant.VerificationFileNameIncorrect=檔案名稱不正確
zhHant.VerificationFileSizeIncorrect=檔案大小不正確
zhHant.VerificationFileTagIncorrect=檔案的標記不正確
zhHant.VerificationKeyNotFound=簽章檔 "%1" 使用了未知的金鑰
zhHant.VerificationSignatureDoesntExist=簽章檔 "%1" 不存在
zhHant.VerificationSignatureInvalid=簽章檔 "%1" 無效

[CustomMessages]
en.What=What will be installed, why, and how big
en.WhatSub=Nothing is installed into Windows itself. Everything goes into the folder you choose.
en.WhatText=ALWAYS (download about 2.4 GB, on disk about 3.3 GB)%n  - Python 3.12, only for FrameForge: runs the program (python.org's package on nuget.org)%n  - Python packages: pictures and video (NumPy, Pillow, OpenCV, PyAV), the window (pywebview), YouTube (yt-dlp, Deno)%n  - ONNX Runtime and NVIDIA's CUDA libraries (only with an NVIDIA card): tagging on the graphics card%n  - haruka-tagger model, 0.85 GB: writes the tags%n  - anime_classification model, 0.15 GB: tells drawings from other video frames%n%nOPTIONAL, LoRA training (download about 10 GB, on disk about 13 GB, NVIDIA card)%n  - PyTorch and kohya's sd-scripts: training%n  - Anima Base 1.0 model files, 5.6 GB (not downloaded if ComfyUI already has them)%n%nOPTIONAL, quality scores (download about 6 GB, on disk 1.4 GB, needs LoRA training)%n  - SigLIP 2 and an anime aesthetic scorer: sorts pictures by quality%n%nOPTIONAL, ComfyUI nodes (under 1 MB)%n%nLater, only when you use them: pixiv downloader (gallery-dl), other base models (about 7 GB each).%nYour pictures and LoRAs are never removed by the uninstaller.
en.Licences=Licences of the AI models
en.LicencesSub=The models belong to their makers and have their own terms.
en.LicencesText=Anima Base 1.0 is under the CircleStone Labs Non-Commercial License: the model and LoRAs made from it are for non-commercial use (individuals may sell their own LoRAs; pictures you draw may be used commercially).%nhttps://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md%n%nAll other licences are listed in THIRD_PARTY_NOTICES.md.
en.Accept=I have read these terms and accept them
en.Train=LoRA training (Anima), about 13 GB
en.Score=Quality scores, about 1.4 GB
en.Nodes=FrameForge nodes for ComfyUI
en.Program=FrameForge (required)
en.Search=Frame Search: a ranking of the characters drawn a lot lately
en.Desktop=Desktop shortcut
en.NodesDir=Where is ComfyUI's custom_nodes folder?
en.NodesDirSub=The FrameForge nodes are copied there.
en.NoNodes=Choose ComfyUI's custom_nodes folder.
en.Downloading=Downloading and setting up. A window shows the progress; this can take a long time.
en.FailedTitle=Setup failed
en.Failed=FrameForge was not installed completely.%n%nCheck the internet connection, then start "%1" from the Start menu: it goes on where it stopped.%n%nLog file:%n%2
en.Again=FrameForge setup (again)
en.Already=FrameForge %1 is already installed in:%n%2%n%nInstalling over it keeps your pictures, LoRAs and settings.
en.Over=Install over it
en.Stop=Cancel
en.Running=FrameForge or Frame Search is still running.%n%nClose it and check again. If a training is running, let it finish first.
en.Check=Check again
en.Remove=Uninstall FrameForge
en.Custom=Custom
en.DeleteModels=Also delete the downloaded AI models (tagger, classifier, scorer, Anima)?%n%nYour pictures and LoRAs stay in any case. Choose No if ComfyUI reads these model files.
ko.What=무엇이, 왜, 얼마나 깔리는지
ko.WhatSub=윈도우에는 아무것도 설치하지 않고, 고른 폴더 안에만 넣습니다.
ko.WhatText=항상 설치 (받는 양 약 2.4GB, 설치 후 약 3.3GB)%n  - Python 3.12, FrameForge 전용: 프로그램 실행 (nuget.org의 python.org 배포본)%n  - 파이썬 패키지: 그림과 영상(NumPy, Pillow, OpenCV, PyAV), 창(pywebview), 유튜브(yt-dlp, Deno)%n  - ONNX Runtime과 NVIDIA CUDA 라이브러리(NVIDIA 그래픽카드가 있을 때만): 그래픽카드로 태깅%n  - haruka-tagger 모델 0.85GB: 태그 달기%n  - anime_classification 모델 0.15GB: 영상에서 그림인 장면 가려내기%n%n선택: LoRA 굽기 (받는 양 약 10GB, 설치 후 약 13GB, NVIDIA 필요)%n  - PyTorch와 kohya sd-scripts: 학습%n  - Anima Base 1.0 모델 5.6GB (컴피에 이미 있으면 받지 않음)%n%n선택: 품질 점수 (받는 양 약 6GB, 설치 후 1.4GB, LoRA 굽기 필요)%n  - SigLIP 2와 애니 그림 채점 모델: 그림을 품질순으로 정렬%n%n선택: ComfyUI 노드 (1MB 미만)%n%n나중에 쓸 때만 받는 것: 픽시브 받기 프로그램(gallery-dl), 다른 베이스 모델(하나에 약 7GB).%n제거해도 그림과 LoRA는 지우지 않습니다.
ko.Licences=AI 모델의 라이선스
ko.LicencesSub=모델은 만든 곳의 것이며 각자의 조건이 있습니다.
ko.LicencesText=Anima Base 1.0은 CircleStone Labs 비상업 라이선스입니다. 모델과 그것으로 만든 LoRA는 비상업 용도입니다(개인이 자기 LoRA를 파는 것은 허용, 뽑은 그림은 상업적으로 써도 됨).%nhttps://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md%n%n나머지 라이선스는 THIRD_PARTY_NOTICES.md에 있습니다.
ko.Accept=위 조건을 읽었고 동의합니다
ko.Train=LoRA 굽기 (Anima), 약 13GB
ko.Score=품질 점수, 약 1.4GB
ko.Nodes=ComfyUI용 FrameForge 노드
ko.Program=FrameForge (필수)
ko.Search=Frame Search: 요즘 많이 그려지는 캐릭터 순위 보기
ko.Desktop=바탕 화면에 바로 가기 만들기
ko.NodesDir=ComfyUI의 custom_nodes 폴더는 어디인가요?
ko.NodesDirSub=FrameForge 노드를 그 폴더에 복사합니다.
ko.NoNodes=ComfyUI의 custom_nodes 폴더를 골라 주세요.
ko.Downloading=내려받아 설치하는 중입니다. 진행 상황은 따로 뜨는 창에 보이며 오래 걸릴 수 있습니다.
ko.FailedTitle=설치에 실패했습니다
ko.Failed=FrameForge 설치가 끝나지 않았습니다.%n%n인터넷 연결을 확인한 뒤 시작 메뉴의 "%1"를 누르면 멈춘 곳부터 이어집니다.%n%n로그 파일:%n%2
ko.Again=FrameForge 설치 다시 하기
ko.Already=FrameForge %1이(가) 이미 설치돼 있습니다.%n%2%n%n덮어서 설치해도 그림, LoRA, 설정은 그대로 남습니다.
ko.Over=덮어서 설치
ko.Stop=취소
ko.Running=FrameForge나 Frame Search가 아직 켜져 있습니다.%n%n모두 닫고 다시 확인을 눌러 주세요. 굽는 중이면 끝난 뒤에 해 주세요.
ko.Check=다시 확인
ko.Remove=FrameForge 제거
ko.Custom=사용자 지정
ko.DeleteModels=받은 AI 모델(태거, 분류기, 채점기, Anima)도 지울까요?%n%n그림과 LoRA는 어느 쪽이든 남습니다. 컴피가 이 모델 파일을 읽고 있으면 "아니요"를 고르세요.
ja.What=何を、なぜ、どれだけインストールするか
ja.WhatSub=Windows 本体には何もインストールしません。すべて選んだフォルダーの中に入ります。
ja.WhatText=必ずインストール（ダウンロード約 2.4 GB、ディスク上で約 3.3 GB）%n  - Python 3.12、FrameForge 専用: プログラムの実行（nuget.org にある python.org のパッケージ）%n  - Python パッケージ: 画像と動画（NumPy、Pillow、OpenCV、PyAV）、ウィンドウ（pywebview）、YouTube（yt-dlp、Deno）%n  - ONNX Runtime と NVIDIA の CUDA ライブラリ（NVIDIA カードがある場合のみ）: グラフィックカードでタグ付け%n  - haruka-tagger モデル 0.85 GB: タグを付ける%n  - anime_classification モデル 0.15 GB: 動画のコマからイラストを見分ける%n%n任意、LoRA学習（ダウンロード約 10 GB、ディスク上で約 13 GB、NVIDIA カードが必要）%n  - PyTorch と kohya の sd-scripts: 学習%n  - Anima Base 1.0 モデルファイル 5.6 GB（ComfyUI にすでにある場合はダウンロードしません）%n%n任意、品質スコア（ダウンロード約 6 GB、ディスク上で 1.4 GB、LoRA学習が必要）%n  - SigLIP 2 とアニメ画像の美的スコアラー: 画像を品質順に並べる%n%n任意、ComfyUI ノード（1 MB 未満）%n%n後で、使うときだけ: pixiv ダウンローダー（gallery-dl）、ほかのベースモデル（1 つ約 7 GB）。%nアンインストーラーが画像と LoRA を削除することはありません。
ja.Licences=AI モデルのライセンス
ja.LicencesSub=モデルは制作元のもので、それぞれの利用条件があります。
ja.LicencesText=Anima Base 1.0 は CircleStone Labs 非商用ライセンス（CircleStone Labs Non-Commercial License）です。モデルとそこから作った LoRA は非商用です（個人が自分の LoRA を販売することは可能で、描いた画像は商用利用できます）。%nhttps://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md%n%nそのほかのライセンスは THIRD_PARTY_NOTICES.md に記載しています。
ja.Accept=これらの条件を読み、同意します
ja.Train=LoRA学習（Anima）、約 13 GB
ja.Score=品質スコア、約 1.4 GB
ja.Nodes=ComfyUI 用 FrameForge ノード
ja.Program=FrameForge（必須）
ja.Search=Frame Search: 最近よく描かれているキャラクターのランキング
ja.Desktop=デスクトップにショートカットを作成する
ja.NodesDir=ComfyUI の custom_nodes フォルダーはどこですか？
ja.NodesDirSub=FrameForge ノードをそこにコピーします。
ja.NoNodes=ComfyUI の custom_nodes フォルダーを選んでください。
ja.Downloading=ダウンロードしてセットアップしています。進行状況は別のウィンドウに表示されます。長くかかることがあります。
ja.FailedTitle=セットアップに失敗しました
ja.Failed=FrameForge のインストールは完了していません。%n%nインターネット接続を確認してから、スタートメニューの「%1」を実行してください。中断したところから再開します。%n%nログファイル:%n%2
ja.Again=FrameForge セットアップ（再実行）
ja.Already=FrameForge %1 はすでにインストールされています。%n%2%n%n上書きインストールしても、画像、LoRA、設定はそのまま残ります。
ja.Over=上書きインストール
ja.Stop=キャンセル
ja.Running=FrameForge または Frame Search がまだ実行中です。%n%nすべて閉じてから「再確認」を押してください。学習中の場合は、終わってから行ってください。
ja.Check=再確認
ja.Remove=FrameForge のアンインストール
ja.Custom=カスタム
ja.DeleteModels=ダウンロードした AI モデル（タガー、分類器、スコアラー、Anima）も削除しますか？%n%n画像と LoRA はどちらを選んでも残ります。ComfyUI がこれらのモデルファイルを読み込んでいる場合は「いいえ」を選んでください。
es.What=Qué se va a instalar, para qué y cuánto ocupa
es.WhatSub=No se instala nada dentro de Windows. Todo va a la carpeta que elijas.
es.WhatText=SIEMPRE (descarga de unos 2,4 GB, unos 3,3 GB en disco)%n  - Python 3.12, solo para FrameForge: ejecuta el programa (paquete de python.org en nuget.org)%n  - Paquetes de Python: imágenes y vídeo (NumPy, Pillow, OpenCV, PyAV), la ventana (pywebview), YouTube (yt-dlp, Deno)%n  - ONNX Runtime y las bibliotecas CUDA de NVIDIA (solo con una tarjeta NVIDIA): etiquetado con la tarjeta gráfica%n  - Modelo haruka-tagger, 0,85 GB: escribe las etiquetas%n  - Modelo anime_classification, 0,15 GB: distingue los dibujos de otros fotogramas de vídeo%n%nOPCIONAL, entrenamiento de LoRA (descarga de unos 10 GB, unos 13 GB en disco, tarjeta NVIDIA)%n  - PyTorch y sd-scripts de kohya: entrenamiento%n  - Archivos del modelo Anima Base 1.0, 5,6 GB (no se descargan si ComfyUI ya los tiene)%n%nOPCIONAL, puntuaciones de calidad (descarga de unos 6 GB, 1,4 GB en disco, requiere el entrenamiento de LoRA)%n  - SigLIP 2 y un puntuador estético de anime: ordena las imágenes por calidad%n%nOPCIONAL, nodos de ComfyUI (menos de 1 MB)%n%nMás tarde, solo cuando los uses: descargador de pixiv (gallery-dl), otros modelos base (unos 7 GB cada uno).%nEl desinstalador nunca elimina tus imágenes ni tus LoRA.
es.Licences=Licencias de los modelos de IA
es.LicencesSub=Los modelos pertenecen a sus creadores y tienen sus propias condiciones.
es.LicencesText=Anima Base 1.0 está bajo la licencia no comercial de CircleStone Labs (CircleStone Labs Non-Commercial License): el modelo y los LoRA creados a partir de él son para uso no comercial (los particulares pueden vender sus propios LoRA; las imágenes que dibujes pueden usarse comercialmente).%nhttps://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md%n%nTodas las demás licencias figuran en THIRD_PARTY_NOTICES.md.
es.Accept=He leído estas condiciones y las acepto
es.Train=Entrenamiento de LoRA (Anima), unos 13 GB
es.Score=Puntuaciones de calidad, unos 1,4 GB
es.Nodes=Nodos de FrameForge para ComfyUI
es.Program=FrameForge (obligatorio)
es.Search=Frame Search: clasificación de los personajes más dibujados últimamente
es.Desktop=Acceso directo en el escritorio
es.NodesDir=¿Dónde está la carpeta custom_nodes de ComfyUI?
es.NodesDirSub=Allí se copian los nodos de FrameForge.
es.NoNodes=Elige la carpeta custom_nodes de ComfyUI.
es.Downloading=Descargando y configurando. Una ventana muestra el progreso; puede tardar mucho.
es.FailedTitle=La instalación ha fallado
es.Failed=FrameForge no se ha instalado por completo.%n%nComprueba la conexión a Internet y abre «%1» en el menú Inicio: continuará donde se detuvo.%n%nArchivo de registro:%n%2
es.Again=Instalación de FrameForge (repetir)
es.Already=FrameForge %1 ya está instalado en:%n%2%n%nAl instalar encima se conservan tus imágenes, LoRA y ajustes.
es.Over=Instalar encima
es.Stop=Cancelar
es.Running=FrameForge o Frame Search siguen abiertos.%n%nCiérralos y pulsa «Comprobar de nuevo». Si hay un entrenamiento en marcha, espera a que termine.
es.Check=Comprobar de nuevo
es.Remove=Desinstalar FrameForge
es.Custom=Personalizada
es.DeleteModels=¿Eliminar también los modelos de IA descargados (etiquetador, clasificador, puntuador, Anima)?%n%nTus imágenes y LoRA se conservan en cualquier caso. Elige No si ComfyUI lee estos archivos de modelo.
zhHans.What=将安装哪些内容、用途和大小
zhHans.WhatSub=不会向 Windows 本身安装任何东西。所有内容都放在您选择的文件夹中。
zhHans.WhatText=必装（下载约 2.4 GB，占用磁盘约 3.3 GB）%n  - Python 3.12，仅供 FrameForge 使用：运行程序（nuget.org 上的 python.org 软件包）%n  - Python 软件包：图片和视频（NumPy、Pillow、OpenCV、PyAV）、窗口（pywebview）、YouTube（yt-dlp、Deno）%n  - ONNX Runtime 和 NVIDIA 的 CUDA 库（仅限装有 NVIDIA 显卡时）：用显卡打标%n  - haruka-tagger 模型 0.85 GB：生成标签%n  - anime_classification 模型 0.15 GB：从视频帧中区分出绘画%n%n可选，LoRA训练（下载约 10 GB，占用磁盘约 13 GB，需要 NVIDIA 显卡）%n  - PyTorch 和 kohya 的 sd-scripts：训练%n  - Anima Base 1.0 模型文件 5.6 GB（如果 ComfyUI 已有则不下载）%n%n可选，质量评分（下载约 6 GB，占用磁盘 1.4 GB，需要 LoRA训练）%n  - SigLIP 2 和一个动漫美学评分器：按质量给图片排序%n%n可选，ComfyUI 节点（不到 1 MB）%n%n以后用到时才下载：pixiv 下载工具（gallery-dl）、其他基础模型（每个约 7 GB）。%n卸载程序绝不会删除您的图片和 LoRA。
zhHans.Licences=AI 模型的许可证
zhHans.LicencesSub=模型归各自的制作者所有，并有各自的使用条款。
zhHans.LicencesText=Anima Base 1.0 采用 CircleStone Labs 非商业许可证（CircleStone Labs Non-Commercial License）：该模型以及用它制作的 LoRA 仅限非商业用途（个人可以出售自己的 LoRA；您绘制的图片可以商用）。%nhttps://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md%n%n其他所有许可证见 THIRD_PARTY_NOTICES.md。
zhHans.Accept=我已阅读并接受这些条款
zhHans.Train=LoRA训练（Anima），约 13 GB
zhHans.Score=质量评分，约 1.4 GB
zhHans.Nodes=用于 ComfyUI 的 FrameForge 节点
zhHans.Program=FrameForge（必选）
zhHans.Search=Frame Search：查看最近画得多的角色排行
zhHans.Desktop=创建桌面快捷方式
zhHans.NodesDir=ComfyUI 的 custom_nodes 文件夹在哪里？
zhHans.NodesDirSub=FrameForge 节点将复制到该文件夹。
zhHans.NoNodes=请选择 ComfyUI 的 custom_nodes 文件夹。
zhHans.Downloading=正在下载并安装。进度显示在另一个窗口中，可能需要很长时间。
zhHans.FailedTitle=安装失败
zhHans.Failed=FrameForge 尚未安装完成。%n%n请检查网络连接，然后从开始菜单运行“%1”，将从中断处继续。%n%n日志文件:%n%2
zhHans.Again=FrameForge 安装（重新运行）
zhHans.Already=已安装 FrameForge %1：%n%2%n%n覆盖安装会保留图片、LoRA 和设置。
zhHans.Over=覆盖安装
zhHans.Stop=取消
zhHans.Running=FrameForge 或 Frame Search 仍在运行。%n%n请全部关闭后点击“重新检查”。如果正在训练，请等训练结束。
zhHans.Check=重新检查
zhHans.Remove=卸载 FrameForge
zhHans.Custom=自定义
zhHans.DeleteModels=是否同时删除已下载的 AI 模型（打标器、分类器、评分器、Anima）？%n%n无论如何，您的图片和 LoRA 都会保留。如果 ComfyUI 正在读取这些模型文件，请选择“否”。
zhHant.What=將安裝哪些內容、用途和大小
zhHant.WhatSub=不會在 Windows 本身安裝任何東西。所有內容都放在您選擇的資料夾中。
zhHant.WhatText=必裝（下載約 2.4 GB，占用磁碟約 3.3 GB）%n  - Python 3.12，僅供 FrameForge 使用：執行程式（nuget.org 上的 python.org 套件）%n  - Python 套件：圖片和影片（NumPy、Pillow、OpenCV、PyAV）、視窗（pywebview）、YouTube（yt-dlp、Deno）%n  - ONNX Runtime 和 NVIDIA 的 CUDA 程式庫（僅限裝有 NVIDIA 顯示卡時）：用顯示卡打標%n  - haruka-tagger 模型 0.85 GB：產生標籤%n  - anime_classification 模型 0.15 GB：從影片畫格中分辨出繪圖%n%n選用，LoRA訓練（下載約 10 GB，占用磁碟約 13 GB，需要 NVIDIA 顯示卡）%n  - PyTorch 和 kohya 的 sd-scripts：訓練%n  - Anima Base 1.0 模型檔案 5.6 GB（如果 ComfyUI 已有則不下載）%n%n選用，質量評分（下載約 6 GB，占用磁碟 1.4 GB，需要 LoRA訓練）%n  - SigLIP 2 和一個動漫美學評分器：依質量排序圖片%n%n選用，ComfyUI 節點（不到 1 MB）%n%n之後用到時才下載：pixiv 下載工具（gallery-dl）、其他基礎模型（每個約 7 GB）。%n解除安裝程式絕不會刪除您的圖片和 LoRA。
zhHant.Licences=AI 模型的授權條款
zhHant.LicencesSub=模型歸各自的製作者所有，並有各自的使用條款。
zhHant.LicencesText=Anima Base 1.0 採用 CircleStone Labs 非商業授權（CircleStone Labs Non-Commercial License）：該模型以及用它製作的 LoRA 僅限非商業用途（個人可以販售自己的 LoRA；您繪製的圖片可以商用）。%nhttps://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md%n%n其他所有授權條款見 THIRD_PARTY_NOTICES.md。
zhHant.Accept=我已閱讀並接受這些條款
zhHant.Train=LoRA訓練（Anima），約 13 GB
zhHant.Score=質量評分，約 1.4 GB
zhHant.Nodes=用於 ComfyUI 的 FrameForge 節點
zhHant.Program=FrameForge（必選）
zhHant.Search=Frame Search：查看最近常被畫的角色排行
zhHant.Desktop=建立桌面捷徑
zhHant.NodesDir=ComfyUI 的 custom_nodes 資料夾在哪裡？
zhHant.NodesDirSub=FrameForge 節點會複製到該資料夾。
zhHant.NoNodes=請選擇 ComfyUI 的 custom_nodes 資料夾。
zhHant.Downloading=正在下載並安裝。進度顯示在另一個視窗中，可能需要很長時間。
zhHant.FailedTitle=安裝失敗
zhHant.Failed=FrameForge 尚未安裝完成。%n%n請確認網路連線，然後從開始功能表執行「%1」，會從中斷處繼續。%n%n記錄檔:%n%2
zhHant.Again=FrameForge 安裝（重新執行）
zhHant.Already=已安裝 FrameForge %1：%n%2%n%n覆蓋安裝會保留圖片、LoRA 和設定。
zhHant.Over=覆蓋安裝
zhHant.Stop=取消
zhHant.Running=FrameForge 或 Frame Search 仍在執行。%n%n請全部關閉後按「重新檢查」。如果正在訓練，請等訓練結束。
zhHant.Check=重新檢查
zhHant.Remove=解除安裝 FrameForge
zhHant.Custom=自訂
zhHant.DeleteModels=是否同時刪除已下載的 AI 模型（打標器、分類器、評分器、Anima）？%n%n無論如何，您的圖片和 LoRA 都會保留。如果 ComfyUI 正在讀取這些模型檔案，請選擇「否」。

[Types]
Name: "custom"; Description: "{cm:Custom}"; Flags: iscustom

[Components]
Name: "program"; Description: "{cm:Program}"; Types: custom; Flags: fixed
Name: "search"; Description: "{cm:Search}"; Types: custom
Name: "train"; Description: "{cm:Train}"; ExtraDiskSpaceRequired: 14280710000; Flags: checkablealone
Name: "train\score"; Description: "{cm:Score}"; ExtraDiskSpaceRequired: 1503238553; Flags: dontinheritcheck
Name: "nodes"; Description: "{cm:Nodes}"

[Tasks]
Name: "desktop"; Description: "{cm:Desktop}"

[Files]
; what the person may have edited is never written over
Source: "..\captions.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\characters.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\crop_boxes.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Excludes: "\captions.json,\characters.json,\crop_boxes.json,\.made-by-build_public,\installer\Output,__pycache__,\.github,\.github\*,\FrameSearch,\FrameSearch\*"
Source: "..\FrameSearch\*"; DestDir: "{app}\FrameSearch"; Components: search; Flags: recursesubdirs ignoreversion; Excludes: "__pycache__"

[InstallDelete]
; Frame Search unticked over a copy that had it: its program files go, what it recorded (FrameSearch\data) stays
Type: files; Name: "{app}\FrameSearch.exe"; Components: not search; Check: SearchWasThere
Type: files; Name: "{autoprograms}\Frame Search.lnk"; Components: not search; Check: SearchWasThere
Type: files; Name: "{app}\FrameSearch\*.py"; Components: not search; Check: SearchWasThere
Type: files; Name: "{app}\FrameSearch\*.bat"; Components: not search; Check: SearchWasThere
Type: files; Name: "{app}\FrameSearch\README.md"; Components: not search; Check: SearchWasThere
Type: files; Name: "{app}\FrameSearch\icon.ico"; Components: not search; Check: SearchWasThere
Type: filesandordirs; Name: "{app}\FrameSearch\screens"; Components: not search; Check: SearchWasThere
Type: filesandordirs; Name: "{app}\FrameSearch\words"; Components: not search; Check: SearchWasThere
Type: filesandordirs; Name: "{app}\FrameSearch\launcher"; Components: not search; Check: SearchWasThere
Type: filesandordirs; Name: "{app}\FrameSearch\__pycache__"; Components: not search; Check: SearchWasThere
Type: dirifempty; Name: "{app}\FrameSearch"; Components: not search; Check: SearchWasThere

[Icons]
Name: "{autoprograms}\{#App}"; Filename: "{app}\FrameForge.exe"; WorkingDir: "{app}"; AppUserModelID: "FrameForge"
Name: "{autodesktop}\{#App}"; Filename: "{app}\FrameForge.exe"; WorkingDir: "{app}"; AppUserModelID: "FrameForge"; Tasks: desktop
; the name FrameSearch.exe itself gives its Start menu shortcut
Name: "{autoprograms}\Frame Search"; Filename: "{app}\FrameSearch.exe"; WorkingDir: "{app}"; AppUserModelID: "FrameSearch"; Components: search
Name: "{autoprograms}\{cm:Again}"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "{code:SetupLine}"; WorkingDir: "{app}"; IconFilename: "{app}\studio\icon.ico"
; through explorer.exe: Start and its search leave out a shortcut that points at the uninstaller itself
Name: "{autoprograms}\{cm:Remove}"; Filename: "{win}\explorer.exe"; Parameters: """{uninstallexe}"""; IconFilename: "{app}\studio\icon.ico"; AppUserModelID: "FrameForge.Remove"

[Run]
Filename: "{app}\FrameForge.exe"; Description: "{#App}"; Flags: postinstall nowait skipifsilent; Check: SetupWorked

[UninstallRun]
; takes our entry out of ComfyUI's extra_model_paths.yaml again; the rest of that file stays
Filename: "{app}\.venv\Scripts\python.exe"; Parameters: "-X utf8 ""{app}\installer\setup.py"" --unlink"; WorkingDir: "{app}"; Flags: runhidden skipifdoesntexist; RunOnceId: "UnlinkComfy"

[UninstallDelete]
; only what the setup itself made. artists, loras, loras_approved, datasets, pictures, videos and settings stay.
; python goes in [Code], and only when it is ours: the setup leaves a python folder that is not ours alone, so removing must too
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\trainer\venv"
Type: filesandordirs; Name: "{app}\trainer\sd-scripts"
Type: files; Name: "{app}\trainer\installed.txt"
Type: files; Name: "{app}\trainer\requirements.txt"
Type: filesandordirs; Name: "{app}\pixiv_tool"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\studio\__pycache__"
Type: filesandordirs; Name: "{app}\models\quality\__pycache__"
Type: files; Name: "{app}\FrameForge.exe"
Type: files; Name: "{app}\FrameSearch.exe"
Type: files; Name: "{app}\setup.log"
Type: files; Name: "{app}\installer\comfy-link.txt"
Type: files; Name: "{app}\installer\lang.txt"

[Code]
var
  LicencePage: TWizardPage;
  AcceptBox: TNewCheckBox;
  NodesPage: TInputDirWizardPage;
  Worked, Failed, HadSearch: Boolean;

{ Was Frame Search in this folder before this run? Noted before anything is deleted. }
function SearchWasThere: Boolean;
begin
  Result := HadSearch;
end;

procedure AcceptClicked(Sender: TObject);
begin
  WizardForm.NextButton.Enabled := AcceptBox.Checked;
end;

{ Is any program whose file lies in Folder running (FrameForge, Frame Search, or a training without a window)?
  Only the full path of the file counts, so a copy somewhere else does not. }
function RunningFrom(Folder: String): Boolean;
var
  Locator, Service, List, Path: Variant;
  I: Integer;
  Prefix, Exe: String;
begin
  Result := False;
  if Folder = '' then exit;
  Prefix := Lowercase(AddBackslash(Folder));
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\cimv2');
    List := Service.ExecQuery('SELECT ExecutablePath FROM Win32_Process');
    for I := 0 to List.Count - 1 do
    begin
      Path := List.ItemIndex(I).ExecutablePath;
      if not VarIsNull(Path) then
      begin
        Exe := Path;
        if Pos(Prefix, Lowercase(Exe)) = 1 then
        begin
          Log('Running from the program folder: ' + Exe);
          Result := True;
          exit;
        end;
      end;
    end;
  except
    Log('Could not list the running programs: ' + GetExceptionMessage);
  end;
end;

function Words(const Name: String): String;
begin
  Result := CustomMessage(Name);
  StringChangeEx(Result, '%n', #13#10, True);
end;

{ True once nothing runs from Folder; False if the person gives up. Never closes anything. }
function WaitUntilClosed(Folder: String): Boolean;
begin
  Result := True;
  while Result and RunningFrom(Folder) do
    Result := TaskDialogMsgBox('', Words('Running'), mbInformation, MB_OKCANCEL, [CustomMessage('Check'), CustomMessage('Stop')], 0) = IDOK;
end;

{ Inno Setup has no way to end a silent setup with a code of our own before it changes anything. }
procedure ExitProcess(Code: Cardinal);
external 'ExitProcess@kernel32.dll stdcall';

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  HadSearch := FileExists(ExpandConstant('{app}\FrameSearch\run.py')) or FileExists(ExpandConstant('{app}\FrameSearch.exe'));
  if not RunningFrom(ExpandConstant('{app}')) then exit;
  if WizardSilent then ExitProcess(10);
  if not WaitUntilClosed(ExpandConstant('{app}')) then Result := Words('Running');
end;

{ Over an installed copy: a person is asked first, and nothing may be running from its folder.
  A silent setup asks nothing; with something running it ends with code 10 before it changes a file. }
function InitializeSetup: Boolean;
var
  Version, Folder, Body: String;
  Found: Boolean;
begin
  Result := True;
  Found := RegQueryStringValue(HKA, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{7C1E4B52-3A0F-4C8E-9E57-FF0F4A9B2C11}_is1', 'Inno Setup: App Path', Folder);
  if WizardSilent then
  begin
    if RunningFrom(ExpandConstant('{param:DIR|' + Folder + '}')) then ExitProcess(10);
    exit;
  end;
  if not Found then exit;
  if not RegQueryStringValue(HKA, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{7C1E4B52-3A0F-4C8E-9E57-FF0F4A9B2C11}_is1', 'DisplayVersion', Version) then Version := '';
  Body := Words('Already');
  Body := FmtMessage(Body, [Version, Folder]);
  Result := TaskDialogMsgBox('', Body, mbInformation, MB_OKCANCEL, [CustomMessage('Over'), CustomMessage('Stop')], 0) = IDOK;
  if Result then Result := WaitUntilClosed(Folder);
end;

procedure InitializeWizard;
var
  What: TOutputMsgMemoWizardPage;
  Terms: TNewMemo;
begin
  What := CreateOutputMsgMemoPage(wpWelcome, CustomMessage('What'), CustomMessage('WhatSub'), '', '');
  What.RichEditViewer.Lines.Text := CustomMessage('WhatText');  { the page's own text argument is not Unicode }
  LicencePage := CreateCustomPage(wpSelectComponents, CustomMessage('Licences'), CustomMessage('LicencesSub'));
  Terms := TNewMemo.Create(LicencePage);
  Terms.Parent := LicencePage.Surface;
  Terms.Width := LicencePage.SurfaceWidth;
  Terms.Height := LicencePage.SurfaceHeight - ScaleY(32);
  Terms.ReadOnly := True;
  Terms.ScrollBars := ssVertical;
  Terms.Text := CustomMessage('LicencesText');
  AcceptBox := TNewCheckBox.Create(LicencePage);
  AcceptBox.Parent := LicencePage.Surface;
  AcceptBox.Top := LicencePage.SurfaceHeight - ScaleY(24);
  AcceptBox.Width := LicencePage.SurfaceWidth;
  AcceptBox.Height := ScaleY(20);
  AcceptBox.Caption := CustomMessage('Accept');
  AcceptBox.OnClick := @AcceptClicked;
  NodesPage := CreateInputDirPage(LicencePage.ID, CustomMessage('NodesDir'), CustomMessage('NodesDirSub'), '', False, '');
  NodesPage.Add('');
end;

{ What to say when setup.ps1 failed. }
procedure FailureText(var Title, Body: String);
var
  LogFile: String;
begin
  Title := CustomMessage('FailedTitle');
  Body := CustomMessage('Failed');
  StringChangeEx(Body, '%n', #13#10, True);
  { shorter, so that it fits on the page, and Explorer understands it when it is pasted }
  LogFile := ExpandConstant('{app}\setup.log');
  if Pos(Lowercase(ExpandConstant('{localappdata}\')), Lowercase(LogFile)) = 1 then
    LogFile := '%LOCALAPPDATA%' + Copy(LogFile, Length(ExpandConstant('{localappdata}')) + 1, Length(LogFile));
  Body := FmtMessage(Body, [CustomMessage('Again'), LogFile]);
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Title, Body: String;
begin
  if CurPageID = LicencePage.ID then
    WizardForm.NextButton.Enabled := AcceptBox.Checked;
  if (CurPageID = wpFinished) and Failed then
  begin
    FailureText(Title, Body);
    WizardForm.FinishedHeadingLabel.Caption := Title;
    WizardForm.FinishedLabel.Caption := Body;
    WizardForm.FinishedLabel.Height := WizardForm.FinishedLabel.Parent.ClientHeight - WizardForm.FinishedLabel.Top;
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := ((PageID = LicencePage.ID) and not WizardIsComponentSelected('train'))
         or ((PageID = NodesPage.ID) and not WizardIsComponentSelected('nodes'));
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = NodesPage.ID) and not DirExists(NodesPage.Values[0]) then
  begin
    MsgBox(CustomMessage('NoNodes'), mbError, MB_OK);
    Result := False;
  end;
end;

{ The command line of setup.ps1 for what was chosen. It also goes into the "setup again" shortcut. }
function SetupLine(Param: String): String;
begin
  Result := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\setup.ps1') + '" -Pause -Lang ' + ActiveLanguage;
  if WizardIsComponentSelected('train') then Result := Result + ' -Train';
  if WizardIsComponentSelected('train\score') then Result := Result + ' -Score';
  if WizardIsComponentSelected('nodes') then Result := Result + ' -Nodes "' + RemoveBackslashUnlessRoot(NodesPage.Values[0]) + '"';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Title, Body, Line: String;
begin
  if CurStep = ssPostInstall then
  begin
    { the language FrameForge and Frame Search start in, until the person picks one in them }
    Body := ActiveLanguage;
    if Body = 'zhHans' then Body := 'zh-Hans';
    if Body = 'zhHant' then Body := 'zh-Hant';
    SaveStringToFile(ExpandConstant('{app}\installer\lang.txt'), Body, False);
    WizardForm.StatusLabel.Caption := CustomMessage('Downloading');
    Line := SetupLine('');
    if WizardSilent then StringChangeEx(Line, ' -Pause', '', True);   { nobody is there to press Enter: the exit code says that it failed }
    Worked := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Line, ExpandConstant('{app}'),
                   SW_SHOW, ewWaitUntilTerminated, Code) and (Code = 0);
    Failed := not Worked;
    if Failed then
    begin
      { also the only line there when PowerShell did not run the script at all }
      SaveStringToFile(ExpandConstant('{app}\setup.log'), 'installer: setup.ps1 failed, code ' + IntToStr(Code) + #13#10, True);
      FailureText(Title, Body);
      SuppressibleMsgBox(Body, mbError, MB_OK, IDOK);
    end;
  end;
end;

{ a silent install must not report success when setup.ps1 failed; 0 to 8 are Inno Setup's own codes }
function GetCustomSetupExitCode: Integer;
begin
  Result := 0;
  if Failed then Result := 10;
end;

function SetupWorked: Boolean;
begin
  Result := Worked;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep <> usPostUninstall then exit;
  if FileExists(ExpandConstant('{app}\python\python3.dll')) or FileExists(ExpandConstant('{app}\python\Lib\os.py')) then
    DelTree(ExpandConstant('{app}\python'), True, True, True)
  else
    RemoveDir(ExpandConstant('{app}\python'));
  if SuppressibleMsgBox(CustomMessage('DeleteModels'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) <> IDYES then exit;
  { base checkpoints (illustrious, pony, sdxl) are left: ComfyUI is often told to read them from here }
  DelTree(ExpandConstant('{app}\models\tagger'), True, True, True);
  DelTree(ExpandConstant('{app}\models\anime_classification'), True, True, True);
  DelTree(ExpandConstant('{app}\models\anima'), True, True, True);
  DeleteFile(ExpandConstant('{app}\models\quality\vision.safetensors'));
  DeleteFile(ExpandConstant('{app}\models\quality\style.safetensors'));
  DeleteFile(ExpandConstant('{app}\models\quality\head.safetensors'));
  { what a download of the scorer that did not finish left }
  DeleteFile(ExpandConstant('{app}\models\quality\vision.partial'));
  DelTree(ExpandConstant('{app}\models\quality\download'), True, True, True);
end;
