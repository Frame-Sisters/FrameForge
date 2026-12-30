// Manual text (English). Same keys and markup as ko.js.
window.MANUAL = window.MANUAL || {};
window.MANUAL.en = {
  ui: {
    title: "Frame Sisters Manual", sub: "FrameForge 1.0.0 · Frame Search · Frame Brush", toc: "Contents", fold: "Fold", unfold: "Unfold",
    notes: "Footnotes", top: "Top", back: "Back to text", shot: "Screenshot to come", lang: "Language", sisters: "Three sisters", copy: "Copy", copied: "Copied", select: "Selected. Ctrl+C", src: { m: "measured", c: "code", o: "official" },
    search: "The Frame Sisters manual: install, your first LoRA, the seven steps, Frame Search, Frame Brush and a glossary.",
  },
  shots: {"install-what": "img/en/shot-install-what.webp", "install-parts": "img/en/shot-install-parts.webp", "home": "img/en/shot-home.webp", "install-finish": "img/en/shot-install-finish.webp", "s1": "img/en/shot-s1.webp", "s2": "img/en/shot-s2.webp", "s3": "img/en/shot-s3.webp", "s4": "img/en/shot-s4.webp", "s5": "img/en/shot-s5.webp", "s6": "img/en/shot-s6.webp", "s6-run": "img/en/shot-s6-run.webp", "s7": "img/en/shot-s7.webp", "fs": "img/en/shot-fs.webp", "brush": "img/en/shot-brush.webp"},
  sisters: [
    { img: "forge", name: "Forge-chan", app: "FrameForge (FF)", text: "The eldest, a blacksmith. She collects pictures and trains them into LoRAs.", to: "ff" },
    { img: "search", name: "Search-chan", app: "Frame Search (FS)", text: "The middle one, a detective. She finds the characters people are drawing a lot.", to: "fs" },
    { img: "brush", name: "Brush-chan", app: "Frame Brush", text: "The youngest, a painter. She helps you draw inside ComfyUI.", to: "brush" },
  ],
  body: String.raw`
This manual is for people training their first LoRA. Read it in order and you get from [[install|installation]] to [[walk|your first LoRA]]; words you don't know are in the [[terms|glossary]].

Frame Sisters is three things. **[[ff|FrameForge]]** is a Windows program that takes you from collecting pictures to approving a [[t-lora|LoRA]] in one window, **[[fs|Frame Search]]** is a small program that ranks characters, and **[[brush|Frame Brush]]** is a set of drawing nodes used inside [[t-comfy|ComfyUI]].

== Installation | install

=== What you need | need

| Item | Details |
| Operating system | Windows 10 (1809 or later) or 11, 64-bit |
| Graphics card | Not needed for collecting and picking((Without a graphics card, tagging runs on the CPU and is slow.)). [[s6|Training]] and quality scores need an NVIDIA card |
| Graphics memory | The training screen picks one of 8 GB, 12 GB, or 16 GB and up. Only 16 GB (RTX 5080) has been tested |
| Disk space | See the [[sizes|size table]] below |
| Internet | The installer downloads what it needs |

=== Sizes | sizes

| Part | Download | On disk |
| FrameForge itself (always) | about 2.4 GB((Less on a PC without an NVIDIA card. In a test it downloaded about 1.1 GB and used about 1.5 GB.)) | about 3.3 GB |
| LoRA training (optional) | about 10 GB | about 13 GB |
| Quality scores (optional, needs training) | about 6 GB((About 8 GB of free space is needed while it installs.)) | about 1.4 GB |
| ComfyUI nodes (optional) | under 1 MB | under 1 MB |
| Other base models (only if used) | about 7 GB each | about 7 GB each |

=== Installing | setup

> **If Smart App Control is on, Windows 11 may block the installer** because it is not code-signed, and there is no exception for a single app. To install, you have to turn it off for the whole PC: Windows Security > App & browser control > Smart App Control. This lowers protection for every app, and it is your choice. Recent Windows updates let you turn it back on without reinstalling Windows, though some PCs cannot ([[https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003|Microsoft's page]]).

1. Run the installer ~~FrameForge-Setup~~. The installer comes in English, 한국어, 日本語, Español, 简体中文 and 繁體中文.
2. Read the window that shows what will be installed, why, and how big it is. Nothing is installed into Windows itself; everything goes into the folder you choose.
3. Accept the licence (MIT) and choose the install folder.
4. Choose the parts. Turn on what you need among ~~LoRA training (Anima)~~, ~~Quality scores~~ and ~~FrameForge nodes for ComfyUI~~. ~~Frame Search~~ is on from the start; turn it off if you do not want it.
5. If you chose training, the AI model licence window appears. [[t-anima|Anima]] is for non-commercial use.
6. If you chose the nodes, you are asked for ComfyUI's ~~custom_nodes~~ folder. ComfyUI is not installed for you, so install it first.
7. Press Install. A black window opens and downloads what is needed, which can take a long time. When it finishes you can start the program.

> If installation is interrupted, choose ~~FrameForge setup (again)~~ in the Start menu. It continues where it stopped.

[shot: install-what | Installer | The screen listing what will be installed, why, and how big]
[shot: install-parts | Installer | Choosing parts: Frame Search, training, quality scores, ComfyUI nodes]
[shot: install-finish | Installer | The screen after a successful install]

=== First start | first

Open ~~FrameForge~~ from the desktop or the Start menu. It starts in the language you chose in the installer. To use another language, change it at ~~🌐 Language~~ at the top of the first screen.

=== Uninstalling | remove

Run ~~Uninstall FrameForge~~ from the Start menu, or remove it from Windows' installed apps. Your pictures, training data and LoRAs stay in the folder. You are asked separately whether to delete the downloaded AI models too. Choose ~~No~~ if ComfyUI reads those models.

== Training your first LoRA | walk

Here you train one [[t-character|character]] LoRA from character pictures on your computer. If you have none, you can start by downloading some in [[s1|Collect]].

=== Getting pictures ready | w-ready

Put 20 to 50 good pictures of one character in one folder((A recommendation. For a character with 150 pictures or fewer, 16 repeats per picture are recommended.)). Use only pictures you are allowed to use.

=== Step by step | w-steps

1. On the first screen, under ~~Start something new~~, press ~~Choose a folder~~ and pick the folder. Collecting is skipped and you go to [[s2|2. Clean up]]. Your original files are not changed.
2. In Clean up, fix pictures that have borders with ~~Cut like this~~. You can also leave them and press ~~Next: First pick~~ at the bottom right.
3. In [[s3|First pick]], remove only unusable pictures with ~~Discard (D)~~. Pictures you don't press are kept. Then press ~~Next: Tagging~~.
4. In [[s4|Tagging]], press ~~Add tags~~ and wait. Then press ~~Next: Final selection~~.
5. In [[s5|Final selection]], check that the character name is right and remove odd pictures. Press ~~Next: Training~~.
6. On the [[s6|Training]] screen, set the ~~LoRA name~~ and choose ~~Character~~ under ~~What to learn~~. Leave base model, training amount and strength at the recommended values. Press ~~Start training~~.
7. When the first sample appears, check the colours are not broken and press ~~Train like this~~.
8. When training is done, press ~~Approve~~ on the save you like in [[s7|7. Compare & approve]]. If you installed the ComfyUI nodes, refresh ComfyUI's list and it appears.

> If ComfyUI or a game is running while you train, there may not be enough graphics memory and the job may wait in line.

== The seven steps of FrameForge | ff

The numbers on the left are the steps. ~~Artists~~ is the first screen and one project is one card((On screen a project is called an "artist", even when it is a set of character pictures.)). ~~Continue~~ on a card takes you to the step you were on. The big button at the bottom right moves you to the next step.

=== The same everywhere | common

- The top bar shows what is running. Press it to open ~~Running tasks~~, where you can ~~Stop~~ or ~~Remove~~ them. Tagging, scoring and training run one at a time.
- ~~Open ComfyUI~~ starts ComfyUI or opens its page.
- ~~Copy error info~~ makes text to paste when asking for help. User name, folder paths, login info and artist names are hidden automatically.
- Closing the window stops collecting and tagging; you can continue them later. A LoRA already training keeps training.
- To clear a project from the list, press ~~Remove from list~~. The pictures stay and ~~Reopen~~ brings it back. ~~Delete permanently~~ sends it to the Recycle Bin.

[shot: home | Artists | The three ways to start something new and a few project cards]

=== Step 1: Collect | s1

Start under ~~Start something new~~ on the first screen in one of three ways.

| Way | What it does |
| ~~Download from an address~~ | Enter a YouTube channel or video, or a pixiv artist address, and press ~~Start download~~ |
| ~~Use pictures you already have~~ | ~~Choose a folder~~ or ~~Choose picture files~~. You go straight to [[s2|Clean up]] |
| ~~Download from Danbooru~~ | Choose ~~Included tags~~, set sorting, period, rating and count, then ~~Start download~~ |

**YouTube**: finds the different 2D illustrations in videos and keeps only the best frame of each. Set how many to get in ~~Shorts to get first~~; later only new uploads are downloaded. Members-only videos can't be downloaded.

**pixiv**: the first time, ~~Install~~ the downloader (gallery-dl) and log in in the browser that opens. You can check first with ~~Just 5 as a trial~~.

**Danbooru**: type a few letters in the keyword box and pick from the tag list that appears. Typing the English name is the sure way. If you choose a period you may leave the keyword empty. ~~Excluded tags~~ has bundle buttons such as ~~Exclude other outfits~~. Even with ~~Include NSFW~~, pictures of child characters are always left out.

> Respecting the rights to downloaded pictures and each site's terms is your responsibility.

[shot: s1 | 1. Collect | Danbooru keywords, excluded tags, sorting, period, rating and count]

=== Step 2: Clean up | s2

Cut borders, split long pictures such as webtoons into panels, and group identical pictures. Original files are not changed. You may also move on without doing anything.

- ~~Borders~~ tab: the dotted line shows the suggested cut. Use ~~Cut all as suggested~~, or ~~Cut like this~~ / ~~Don't cut~~ per picture.
- ~~Long pictures~~ tab: with ~~Split by hand~~, click where to cut and press ~~Split like this~~. Clicking a piece leaves it out of training.
- ~~Identical pictures~~ tab: choose ~~Keep only the main one~~ or ~~These are different pictures~~.

[shot: s2 | 2. Clean up | The Borders tab, the dotted box and the cut settings on the right]

=== Step 3: First pick | s3

Press only what you want to throw away. Pictures you don't press are kept((For YouTube downloads, pictures the program is sure about are kept without pressing anything.)).

| Key | What it does |
| F | ~~Keep (F)~~ |
| D | ~~Discard (D)~~ |
| Z | ~~Undo (Z)~~ |
| Arrow keys | Move between pictures |
| Space | View large |

If you installed quality scores, press ~~Score~~ to view ~~Lowest score first~~. Use scores only to set the order.

[shot: s3 | 3. First pick | The picture grid with Keep and Discard on the right]

=== Step 4: Tagging | s4

The kept pictures get [[t-tag|tags]] and [[t-caption|captions]]. Just press ~~Add tags~~. If a training is running, it waits in line until that finishes.

To edit tags, select pictures and press ~~Remove~~ or ~~Add~~. Changes are saved right away.

[shot: s4 | 4. Tagging | The picture grid and the screen for adding and removing tags]

=== Step 5: Final selection | s5

Decide which pictures go into training. Doubtful pictures gather under ~~Check first~~; for characters without a name, type the name once under ~~Nameless groups~~ and the whole group gets it. ~~See balance~~ shows age groups and frequent characters.

| Key | What it does |
| D | ~~Poor after all (D)~~. Recorded in your taste log |
| R | ~~To balance (R)~~. Not recorded |
| F | ~~Put back (F)~~ |
| G | ~~Fine (G)~~ |
| 1 to 4 | Choose the age group |

> Adult pictures of child characters are always left out.

[shot: s5 | 5. Final selection | The Check first tab and the buttons on the right]

=== Step 6: Training | s6

Set the ~~Base model~~ (Anima, Illustrious, SDXL, Pony), ~~What to learn~~ (art style or character), ~~Training amount~~ and ~~Strength~~. Recommended values based on your picture count are already filled in; you can train with them as they are.

- For a character, tags turned on in ~~Looks to tie to the name~~ are removed from the captions, so the name alone brings out that look.
- With ~~Look at the first picture before starting~~ on, one picture is drawn before training and it waits for you. Turn it off if you are leaving right away.
- A [[t-sample|sample picture]] appears at every save. You can ~~Pause~~ or ~~Finish here~~. If training is interrupted, use ~~Resume training~~.

:::fold Recommended picture counts and training amounts
| Base | Art style: works well with | Character: works well with |
| Anima | 100 or more | 20 to 50 |
| Illustrious, SDXL, Pony | 50 or more | 20 to 50 |

The screen calculates the recommended training amount from your picture count. For a character with 150 pictures or fewer it is 16 repeats per picture.
:::

:::fold How long does it take?
The time is shown below ~~Training amount~~. It is based on an RTX 5080 and includes drawing the samples at each save.
:::

If the style hasn't soaked in enough, train again with ~~Strong~~; if pictures break or all look alike, with ~~Light~~.

[shot: s6 | 6. Training | The four groups of settings and the Start training button]
[shot: s6-run | 6. Training | The progress bar and samples during training (example data)]

=== Step 7: Compare & approve | s7

~~Original~~ is on the far left, and saves trained longer are further right. Pick one whose face and clothes are close to the original without breaking((Training longer is not always better.)).

- ~~Approve~~: sends that save to ComfyUI's list. If you installed the nodes, it appears inside the ~~FrameForge~~ folder in ComfyUI.
- ~~Keep the chosen ones, discard the rest~~, ~~Discard this whole LoRA~~: discarded files can be restored from the Windows Recycle Bin.
- ~~Finish this project~~: moves it to the finished projects at the bottom of the artist list.

[shot: s7 | 7. Compare & approve | The original column, the save columns and the Approve button (example data)]

== Frame Search | fs

A sister program that ranks the characters people are drawing a lot. Open ~~Frame Search~~ from the Start menu. If you left it out, run the installer again and turn it on.

1. Choose the ~~Danbooru~~ or ~~pixiv~~ tab.
2. Choose a period: ~~1 day~~, ~~3 days~~, ~~1 week~~, ~~1 month~~ or ~~All time~~. pixiv has no 3 days or All time.
3. If there is no reading or it is old, it reads by itself. This takes a few minutes. Press ~~Read again~~ to refresh.
4. Press ~~Get from Danbooru~~ on a character you like and its tag goes into the keyword box on FrameForge's first screen. You start the download in FrameForge yourself.

~~More~~ has reference numbers such as the count of uploaded pictures. Turn off ~~Hide player stand-ins (Sensei, Commander and the like)~~ to see those characters too.

> The X (Twitter) count is the number of Danbooru pictures whose source is x.com. It is not an exact measure of popularity.

[shot: fs | Frame Search | A ranking screen with a few cards (example data)]

== Frame Brush (ComfyUI) | brush

A set of nodes for writing tags in boxes, stacking LoRAs and drawing pictures inside [[t-comfy|ComfyUI]]. Turn on ~~FrameForge nodes for ComfyUI~~ when [[install|installing]] to get them.

=== Opening | b-open

1. Restart ComfyUI.
2. In the ~~Workflow~~ menu open ~~Browse Templates~~ and choose ~~Frame Brush (4in1)~~ under ~~ComfyUI-FrameForge~~((Menu names may differ a little between ComfyUI versions.)).

The first time, it holds a 2B (NieR: Automata) example and an empty LoRA list. Just write over the text in the boxes. In a test drawing one picture per model (seed 42), Anima, IL and Pony drew a recognisable 2B and original SDXL 1.0 did not.

=== What each node does | b-nodes

| Node | What it does |
| ~~Brush Prompt~~ | Write ~~Positive~~ and ~~Negative~~ tags in separate boxes. Load saved sets from ~~📐 Blueprints~~ |
| ~~Brush LoRA~~ | Stack LoRAs with ~~+ Add LoRA~~ and set their strength. Approved LoRAs appear here too |
| ~~Brush Picture~~ | ~~▶ Draw~~ (Ctrl+Enter). Set seed and size; if you like the result, ~~📐 Save blueprint~~ |
| ~~Brush XY Lab~~ | Draws a grid while varying CFG, steps, LoRA and so on (up to 64 pictures) |
| ~~Brush Korean~~ | Turns a scene written in Korean into English sentences and puts them in the positive box |

- ~~Enlarge to 4K~~, hires and ~~Restyle~~ under a picture appear depending on the picture. ~~Restyle~~ works only on IL, Pony and SDXL pictures.
- ~~Brush Korean~~ needs a separate translation model. The first time you press it, it tells you which files to get and where to put them((The default model is about 5.2 GB.)).

- The tags and recommended settings each model starts with are under [[quality|quality tags by model]].

[shot: brush | Frame Brush (4in1) in ComfyUI | The Prompt and Picture nodes and Brush-chan]

== Quality tags by model | quality

Quality tags are put in front to get cleaner pictures. Below is what Frame Brush fills in for each model at the start. In ~~Brush Prompt~~ they are the ~~Quality~~ box under ~~Positive~~ and the ~~Basic~~ box under ~~Negative~~, folded at first. Changing the model at the top of ~~Brush Picture~~ changes both boxes too. To use them elsewhere, press ~~Copy~~.

=== Anima | q-anima

[copy: Positive | masterpiece, best quality, score_7]
[copy: Negative | worst quality, low quality, score_1, score_2, score_3, blurry, jpeg artifacts, text, speech bubble]

| Steps | CFG | Sampler (scheduler) |
| 30 | 4.5 | er_sde (sgm_uniform) |

- Good to know: tags are lowercase with spaces, and artist tags start with @.
- The [[https://huggingface.co/circlestone-labs/Anima|official guide]] differs a little. It adds safe to the positive, and its negative has artist name and chromatic aberration instead of text and speech bubble. Steps 30 to 50, CFG 4 to 5.
- Some users find that tags like score_7 change the art style. If you don't like the style, try removing it.

=== Illustrious (IL) | q-il

[copy: Positive | masterpiece, best quality]
[copy: Negative | worst quality, bad quality, low quality, lowres, bad anatomy, bad hands, text, speech bubble, signature, watermark]

| Steps | CFG | Sampler (scheduler) |
| 30 | 6 | euler_ancestral (normal) |

- Good to know: very long quality and negative tags can make pictures blurry.
- The WAI-illustrious [[https://civitai.com/models/827184|official guide]] adds amazing quality to the positive, and its negative is shorter: bad quality, worst quality, worst detail, sketch, censor. CFG 5 to 7; v17 uses 15 to 30 steps.

=== Pony | q-pony

[copy: Positive | score_9, score_8_up, score_7_up, source_anime]
[copy: Negative | score_4, score_5, score_6, worst quality, low quality, bad anatomy, text, speech bubble, signature, watermark]

| Steps | CFG | Sampler (scheduler) |
| 28 | 7 | euler_ancestral (normal) |

- Good to know: Pony needs score tags to do its best. Words like masterpiece are not needed.
- The [[https://civitai.com/models/257749/pony-diffusion-v6-xl|official guide]] writes all of score_6_up, score_5_up, score_4_up in the positive too, and says negative tags are mostly unnecessary. 25 steps, Euler a, clip skip 2. ComfyUI already reads SDXL-family models like clip skip 2, so there is nothing to change.
- Putting score_4, score_5, score_6 in the negative is not from the official guide but a common habit among users.

=== SDXL | q-sdxl

[copy: Positive | anime illustration, best quality]
[copy: Negative | worst quality, low quality, lowres, bad anatomy, bad hands, text, signature, watermark]

| Steps | CFG | Sampler (scheduler) |
| 30 | 6 | dpmpp_2m (karras) |

- Good to know: the original SDXL model is not anime-only, so anime illustration is put in the positive.
- The [[https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0|official page]] has no recommended quality tags, negative tags, CFG or sampler. The tags above are the program's choice, and negative tags like these are common among users.

== Common problems | stuck

:::fold Installation did not finish
Choose ~~FrameForge setup (again)~~ in the Start menu. It continues where it stopped. Also check free disk space and your internet connection. If installation fails the last screen says so, and details are in setup.log in the install folder.
:::

:::fold It says there is not enough memory
Close programs that use a lot of memory, such as ComfyUI or games, and press again. It continues where it was. Training drops to a memory-saving setting and continues. It is a little slower, but the result is the same.
:::

:::fold There is no disk space
Free some space and press again. You can discard unused LoRAs in [[s7|step 7]].
:::

:::fold The Start training button doesn't work
Check that there are pictures to train on and that the base model file is ready. If it says ~~Not ready yet~~, run the [[setup|installer]] again and turn on ~~LoRA training (Anima)~~, or run ~~train_setup.bat~~ in the program folder once. For other families, press ~~Download original (7 GB)~~ or ~~Choose my file~~.
:::

:::fold Downloading from YouTube fails
Members-only videos can't be downloaded. If you download a lot in a short time, YouTube may block you for a while. Try again later.
:::

:::fold It says it can't find ComfyUI
Start ComfyUI yourself, then press ~~Open ComfyUI~~ again.
:::

:::fold An approved LoRA doesn't show in ComfyUI
Refresh ComfyUI's list or restart ComfyUI. If you did not turn on the ComfyUI nodes at install, run the [[setup|installer]] again and turn on ~~FrameForge nodes for ComfyUI~~ to connect it.
:::

:::fold A window showed an error
Press ~~Copy error info~~ and paste it into your question. What was saved is still there.
:::

== Glossary | terms

=== LoRA | t-lora
A small file that adds a particular art style or character to an existing image AI.

=== Training | t-bake
Teaching a LoRA. The graphics card works for a long time. → [[s6|6. Training]]

=== Base model, checkpoint | t-base
The large image AI file that a LoRA is added to. A LoRA trained for one base works properly only with the same family.

=== Anima | t-anima
FrameForge's default base model. The model and LoRAs made with it are for non-commercial use. Pictures you draw may be used commercially.

=== Tag | t-tag
A short word saying what is in a picture, such as ~~1girl~~ or ~~smile~~. It follows the Danbooru site's tag style.

=== Caption | t-caption
The set of tags attached to each picture. The AI reads it while training.

=== Art style LoRA, character LoRA | t-character
An art style LoRA learns a way of drawing; a character LoRA learns how one person looks.

=== Sample picture | t-sample
A picture drawn repeatedly with the same tags during training to show how much has soaked in.

=== Save | t-save
A LoRA saved partway through training. You compare them in step 7.

=== ComfyUI | t-comfy
A separate program that runs image AI. It is not installed with FrameForge.

=== Danbooru | t-danbooru
A picture site with well-organised tags.

== For experts (safe to skip) | adv

This chapter is for those curious about the insides. You don't need it to use the program. Each number shows where it comes from: {m} measured ourselves, {c} written in the 1.0.0 program, {o} published by its makers. Speeds were measured on a single RTX 5080 16GB; speeds of other cards are not listed.

=== How the recommended values are set | adv-steps

A LoRA learns by total steps, not by how many times it saw a picture. **Total steps = number of pictures × repeats per picture**. The program divides a target step count by the number of pictures to set the repeats, without going over a cap. A character LoRA with 150 pictures or fewer uses 16 repeats per picture. {c}

| Model | Art style: target steps / repeat cap / strength | Character: target steps / repeat cap / strength |
| Anima | 8,000 / 20 / Strong | 1,500 / 60 / Strong |
| Illustrious | 8,000 / 60 / Normal | 2,000 / 60 / Normal |
| SDXL | 8,000 / 60 / Normal | 2,000 / 60 / Normal |
| Pony | 3,500 / 60 / Strong | 2,000 / 60 / Strong |

Strength is the learning rate. {c}

| Model | Light | Normal | Strong |
| Anima | 0.00002 | 0.00005 | 0.0001 |
| Illustrious, SDXL | 0.00005 | 0.0001 | 0.0003 |
| Pony | 0.0001 | 0.0002 | 0.0004 |

:::fold Why does it learn more gently towards the end?
Anima raises the rate slowly at first (up to 100 steps), holds it, then lowers it to one tenth over the last two fifths. The SDXL family raises it over the first twentieth, then lowers it smoothly (cosine) to the end. {c}
:::

:::fold When are samples drawn and saves made?
With 10 repeats or fewer, every half epoch; with 20 or fewer, every epoch; with more, so that there are no more than 20 saves in all. {c}
:::

:::fold What is a LoRA with -average in its name?
An average of the intermediate saves that weighs later ones more. About 90% comes from the last quarter. It is not made with fewer than 4 saves. {c}
:::

:::fold How far can these recommendations be trusted?
The Anima art style value was checked on one LoRA, and the repeat cap of 20 is a rough value. The Anima character value gathers five write-ups by other people. The SDXL family was only trained up to 1,002 steps, so the grounds are thinner than for Anima, and thinnest of all for the original SDXL model. {c} Look at the results and adjust.
:::

:::fold Other fixed values
LoRA size (rank) is 32; alpha is 32 for Anima and 16 for the SDXL family. Training resolution 1024, one picture at a time (batch 1), AdamW8bit, bf16, seed 42. Anima trains with 5% of captions left empty. {c}
:::

=== Graphics memory | adv-vram

Choosing 8 GB, 12 GB, or 16 GB and up in ~~Graphics card~~ changes the settings as below. The 8 GB and 12 GB settings have not been tested on cards of that size. "Free memory" below is what the program expects to need before starting. {c}

| Choice | Anima | SDXL family |
| 16 GB and up | Default. About 11,000 MB free, samples 1152×1728 | Default. About 10,500 MB free, samples 832×1216 |
| 12 GB | Memory saving level 1. About 8,500 MB, samples 832×1216 | Default. About 10,500 MB, samples 832×1216 |
| 8 GB | Memory saving level 2 (moves part to PC memory). About 6,500 MB | Memory saving (fp8). About 7,200 MB, samples 640×960 |

:::fold What happens if memory runs out during training?
If only a sample fails to draw, it is redrawn smaller or skipped and training goes on. If training stopped, you can continue with a more memory-saving setting. If there is no save yet, as a last resort the LoRA size drops to 16 and the resolution to 768. {c}
:::

=== When the graphics card is used, and how long it takes | adv-time

| Task | Graphics card |
| Collecting, cleaning up (cutting borders) | Not used {c} |
| Telling drawn scenes apart in videos | Not used {c} |
| Tagging | Used if NVIDIA is present {c} |
| Quality scores | Used if NVIDIA is present {c} |
| Training and samples | NVIDIA required {c} |

Tagging, quality scoring and training wait in one line and run one at a time; two never run together. {c}

| On an RTX 5080 16GB | Anima | SDXL family |
| One step | about 1.19 s {m} | about 0.78 s {m} |
| One sample picture | about 47 s {m} | about 8 s {m} |
| Finished LoRA file | about 92 MB {m} | about 170 MB {m} |

The estimate on the training screen is also based on this card. It grows with the number of sample pictures.

:::fold How much disk space is needed?
The program is about 3.3 GB, LoRA training adds about 13 GB, quality scores about 1.4 GB (about 6 GB downloaded during install), and each other base model about 7 GB. During training, resume states of about 300 MB each are kept, up to the last two, and deleted at the end. {c}
:::

=== Tags, duplicates, Danbooru order | adv-tags

| Item | Value |
| Score at which the tagger adds a general tag | 0.35 or higher {c} |
| Score at which the tagger adds a character name | 0.95 or higher {c} |
| Lowest score that is stored | 0.05 {c} |
| Same picture in a video | if 70% or more of one screen is contained in the other {c} |
| Neighbouring scenes treated as the same | if less than 2% differs {c} |

:::fold Rules for adding tagger tags to Danbooru tags
Pictures with fewer than 20 site tags are filled up to 20. With 20 or more, only up to 30% of the site tag count is added. Nothing scoring under 0.35 is added, and where there should be only one tag, such as hair length or colour, no second one is added. All four numbers can be changed in the program window. {c}
:::

:::fold What order is Danbooru's popular sort?
The program downloads by Danbooru's popular order (order:rank) first, and if that is not enough continues with the past year by score, then all time by score. If you set a period, the one-year order is skipped. {c} Danbooru's popular order combines score and upload time and covers the last 2 days of pictures. **Value = log3(score) + (upload time − 2005-05-24) ÷ 35,000 seconds**. [[https://github.com/danbooru/danbooru/blob/master/app/models/post.rb|Danbooru code]] {o}
:::

:::fold Some Danbooru pictures are not downloaded
Without logging in only two tags can be asked at once, so the program asks with the rarest tag and filters the rest after downloading. Adult pictures of characters marked as children are always left out, with no switch to turn that off. {c}
:::

=== Where the files are | adv-files

Inside the install folder. {c}

| Folder / file | Contents |
| artists | Records and choices for each project (artist) |
| datasets | Pictures and captions made for training |
| loras / name | Finished file, intermediate saves, sample (sample pictures), train.log |
| loras_approved | Approved LoRAs. ComfyUI reads from here |
| models, trainer | Downloaded models and training tools |

=== Frequent questions | adv-qa

:::fold I want to change training settings myself
On screen you can change repeats, strength, graphics card and sample tags. The rest has no settings file and is written in train.py (the options part) and recipes.py in the install folder. Editing them may break training, and reinstalling restores them. {c}
:::

:::fold I closed the window or the PC turned off during training
Training continues when the window is closed. If it stopped or the PC turned off, press ~~Resume training~~. It continues from the last save point, or from the start if nothing was saved yet. The PC is kept from going to sleep while training. {c}
:::

:::fold Where do I look after an error?
~~Copy error info~~ copies the graphics card, the step you were on and recent error logs at once. Mail addresses, user names, artist names and token-like text are hidden. Read it once before pasting. The training log is train.log inside loras. {c}
:::

:::fold Does it touch ComfyUI's settings files?
Installing the ComfyUI nodes adds a FrameForge entry to extra_model_paths.yaml. The original is kept once as extra_model_paths.yaml.before-frameforge, and uninstalling removes only that entry. {c}
:::

:::fold Will uninstalling delete my pictures and LoRAs?
No. Pictures, training data, LoRAs and settings stay. Uninstalling asks separately whether to delete downloaded models. Illustrious, Pony and SDXL base models are kept. {c}
:::
`,
};
