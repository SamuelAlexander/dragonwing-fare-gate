"""The storyboard on a single picture: sheet.py <folder with frame-*.png> <out.jpg>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
from look import T, Y
SHOTS = [("1", 2.5, "He taps, and his lane's card appears"), ("2", 3.5, "Boxes appear and move with the heads"), ("3", 6, "Freeze. Each layer lifts out of the picture in turn"), ("4", 4.5, "The ticket, then each head drops onto its time"),
         ("5", 3, "Lane 2 turns red, the message appears"), ("6", 3.5, "2 other people, both tapped. Lane 1 turns green"), ("7", 4.5, "The view widens, a frame runs through steps 1 to 6"), ("8", 2.5, "Alert and counts arrive, and the film ends there")]
folder, M, G, FW = Path(sys.argv[1]), 60, 50, 1000; FH, TXT = FW * 9 // 16, 150; WW, RH = 2 * M + 2 * FW + G, FH + TXT
im = Image.new("RGB", (WW, 130 + 4 * RH + 90), T.INK); d = ImageDraw.Draw(im); Y.put(d, (M, 84), f"Storyboard, {sum(s[1] for s in SHOTS):g} seconds, no sound needed", "ExtraBold", 50); t = 0
for i, (n, s, does) in enumerate(SHOTS):
    x, y = M + (i % 2) * (FW + G), 130 + (i // 2) * RH; im.paste(Image.open(folder / f"frame-{n}.png").resize((FW, FH), Image.LANCZOS), (x, y)); d.rectangle((x - 1, y - 1, x + FW, y + FH), outline=T.LINE, width=2)
    Y.put(d, (x, y + FH + 46), f"{n}   {t:g} to {t + s:g} s", "ExtraBold", 36, T.ACCENT); Y.put(d, (x, y + FH + 90), does, "SemiBold", 30, T.TEXT_2); t += s
Y.put(d, (M, 130 + 4 * RH + 36), "Every number is from our runs on the IQ-9075.", "SemiBold", 30, T.TEXT_2); im.save(sys.argv[2], quality=92); print(im.size, t, "s")
