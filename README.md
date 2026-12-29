# Why the arrows on Windows 11 desktop shortcuts vanish or turn into other pictures

[Описание на русском](README.ru.md)

The small arrow disappears from every shortcut on the desktop, all at once. Some time later another picture takes its place: on my computer a brown box, then a speaker.

| ![](docs/1-arrow.png) | ![](docs/2-nothing.png) | ![](docs/3-box.png) | ![](docs/4-speaker.png) |
|:---:|:---:|:---:|:---:|
| as it should be | the arrows are gone | a box | a speaker |

**To repair it, click an empty spot on the desktop and press F5.** Nothing is wrong with your shortcuts or programs.

The cause is a mistake in Windows: a counter that overflows. It starts again after F5, so the arrows can vanish again some time later. This page explains the mistake and shows how to reproduce it. Correcting it is up to Microsoft.

## Is this your problem?

- All shortcuts on the desktop have changed at the same moment.
- Shortcuts in folder windows still have their arrows.
- F5 on the desktop brings the arrows back.

If you once removed the arrows on purpose, with a program or in the registry, this is something else.

## What goes wrong

Explorer keeps the pictures for the desktop in a list and refers to them by number. The arrow is one of these pictures, and it is laid over the icon of every shortcut. Two mistakes come together.

**1. Explorer wastes numbers.** Whenever a shortcut is updated, Explorer adds all its overlay pictures to the end of the list once more, although they are already in it. On my computer these are nine pictures, the arrow and eight others. I have 45 shortcuts, so one refresh of the desktop uses up 45 × 9 = 405 numbers.

**2. Windows cuts the number of the arrow.** The function `ImageList_SetOverlayImage` in `comctl32.dll` takes a 32-bit number, keeps only 16 bits of it and reports success. The largest number that fits is 32,767.

| Refreshes of the desktop | Number of the arrow | Number kept | What you see |
|---:|---:|---:|---|
| 79 | 32,477 | 32,477 | arrows |
| 80 | 32,882 | −32,654 | nothing, because no picture has a negative number |
| 161 | 65,687 | 151 | picture 151 |

By that time the list consists almost entirely of the same nine pictures, over and over, so one of them stands in for the arrow:

![](docs/nine.png)

Which one it is depends on how many other icons are in the list. One new file on my desktop was enough to turn the box into the speaker. The speaker comes from the part of Windows that shows phones and music players (`wpdshext.dll`), the magnifying glasses come from the search (`explorerframe.dll`).

F5 is not one of these refreshes: it makes Explorer throw the list away and start a new one. The often recommended `ie4uinit.exe -show` does not: when I tried it, it used up another 810 numbers, and the speaker stayed.

## What refreshes the desktop

You do not have to do anything yourself. This is what I have measured:

| | Numbers used up |
|---|---:|
| A shortcut has changed | 9 |
| A folder or a text file on the desktop has changed | 0 |
| A program tells Explorer that the desktop has changed (`SHCNE_UPDATEDIR`) | 405 |
| A USB device is plugged in or removed, 4 times out of 4 | 405 |
| An ISO image is unmounted, 2 times out of 2 | 405 |

In ten hours of ordinary use my desktop used up 28,692 numbers. At that rate the arrows vanish after half a day. The night I saw the box, a phone on a USB cable kept disconnecting and coming back: Windows recorded 169 USB changes in less than an hour.

With fewer shortcuts it takes longer, with more it takes less time.

## See for yourself

You need Windows and [Python](https://www.python.org/downloads/), no other packages.

[`repro/image_list.py`](repro/image_list.py) shows the second mistake on a list of its own. It does not touch your desktop:

```
comctl32.dll 6.0.26100.10248

number given   number kept
          29            29
       32767         32767
       32768        -32768   wrong
       65535            -1   wrong
       65536             0   wrong
       88933         23397   wrong
```

[`repro/desktop.py`](repro/desktop.py) shows the counter of your desktop. With `--to 65600` it also refreshes the desktop until the arrows turn into another picture, which took about four minutes here. Afterwards press F5:

```
45 shortcuts with an arrow

refreshes   numbers used   number of the arrow   number kept
        0            490                   482           482
       20           8590                  8582          8582
       40          16690                 16682         16682
       60          24790                 24782         24782
       80          32890                 32882        -32654   wrong
      100          40990                 40982        -24554   wrong
      120          49090                 49082        -16454   wrong
      140          57190                 57182         -8354   wrong
      160          65290                 65282          -254   wrong
      161          65695                 65687           151   wrong
```

The counter is not documented, so the script reads it from Explorer's memory. It writes nothing there. If your version of Windows keeps the list in another way, the script says so and stops.

## How I found it

1. The first time I rebuilt the icon cache. That brought the arrows back and destroyed every trace.
2. My first guess was a cosmic ray that had flipped a bit in memory. It was closer to the truth than it sounds.
3. The second time I copied Explorer's memory before touching anything. In the desktop's list there was a counter at 88,941, and the arrow and the other overlay pictures had the numbers 23,396 to 23,404. But the last nine pictures in the list were 88,932 to 88,940. In hexadecimal that is `0x5B64…0x5B6C` instead of `0x15B64…0x15B6C`: exactly one bit was missing, in all nine numbers.
4. The list held the same nine pictures 9,875 times.
5. A small test with a list of my own showed that no cosmic ray is needed: `comctl32.dll` loses that bit every time.
6. The table told me what I would see. Number 23,397 was the brown box. Then a new file appeared on the desktop, all numbers moved on by one, and by the table it had to be the speaker. It was.
7. Finally I started with a new list and refreshed the desktop until it broke. The arrows vanished after 80 refreshes, and after 161 the box appeared, as calculated.

## What Microsoft would have to change

- **`comctl32.dll` should keep the whole number,** or at least refuse one that does not fit. [The documentation](https://learn.microsoft.com/en-us/windows/win32/api/commctrl/nf-commctrl-imagelist_setoverlayimage) mentions no limit.
- **Explorer should not add pictures that are already in the list.**

Either should be enough. I have not tried them.

Where to look, in `comctl32.dll` 6.0.26100.10248 for x64 (Windows 11 26H2, build 26300.10253). The names are mine:

| | Virtual table | Inside |
|---|---|---|
| The object behind the desktop's `HIMAGELIST` | `comctl32+0x1E9838` | `+0x58` number of lists, `+0x60` pointer to their addresses |
| Each of these lists | `comctl32+0x1EBBC8` | `+0x120` table of pictures, `+0x128` the numbers kept for the 15 overlay slots |

## What I do not know

- **Other versions of Windows.** I have tried this one only, but two older reports sound like the same mistake. In [December 2021](https://learn.microsoft.com/en-us/answers/questions/4370131/shortcuts-icon-problem) all desktop shortcuts on a Windows 10 computer got a green round picture while a file was being copied on an Android device, then the picture for shared files, and F5 brought the arrows back. In [September 2025](https://techcommunity.microsoft.com/discussions/windowsinsiderprogram/how-to-restore-missing-arrows-from-desktop-shortcut-icons/4454319) the arrows vanished from the desktop of a Windows 11 computer, but not from shortcuts elsewhere. Nobody there has found a cause.
- **Everything that refreshes the desktop.** In the ten hours mentioned above there were only four USB changes, so most of the refreshes had other reasons.
- **The first time.** I have no data from it, only a screenshot. It shows the same speaker.

## License

[MIT](LICENSE). This project is not connected with Microsoft and contains no Microsoft code. The icons in the pictures belong to their owners.

Investigated with [Claude Code](https://claude.com/claude-code).
