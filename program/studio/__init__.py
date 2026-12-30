"""The program window: seven steps from collecting pictures to an approved LoRA.

server.py    what the screens ask for, one address for everything
jobs.py      runs collecting, tagging, scoring and baking; the graphics card does one thing at a time
works.py     one artist with everything known about him or her, from YouTube or from a folder (pixiv)
booru.py     fetches pictures from danbooru by keyword, in a process of its own
prepare.py   small copies, likeness of pictures and blank margins, in a process of its own
scoring.py   quality scores, in a process of its own
taste.py     the record of likes and dislikes that a later AI can learn from
alike.py     groups pictures of characters without a name by the tags they share
compare.py   originals beside the pictures of each saved LoRA, and the approved ones
comfy.py     opens ComfyUI
report.py    the text about an error for a question, without private things
words.py     all texts in the language of the person
screens/     the page shown in the window
The programs beside this folder (collect.py, crop.py, tag.py, train.py ...) do the work and still run on their own.
"""

VERSION = "1.0.0"
