"""Stills on a page: contact.py <out.jpg> <columns> <width> picture ..."""
import sys

from PIL import Image

out, cols, w, fs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
ims = [Image.open(f).convert("RGB") for f in fs]
h = round(w * ims[0].height / ims[0].width)
s = Image.new("RGB", (cols * w, -(-len(ims) // cols) * h))
for i, im in enumerate(ims):
    s.paste(im.resize((w, h), Image.LANCZOS), (i % cols * w, i // cols * h))
s.save(out, quality=90)
