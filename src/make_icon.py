# Generates src/icon.ico (an open padlock on a blue rounded square).
from PIL import Image, ImageDraw
import os

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([8, 8, S - 8, S - 8], radius=56, fill=(88, 101, 242, 255))
# lock body
d.rounded_rectangle([64, 118, 192, 214], radius=18, fill=(255, 255, 255, 255))
# open shackle (shifted right, left leg lifted)
d.arc([92, 46, 196, 150], start=180, end=360, fill=(255, 255, 255, 255), width=20)
d.line([186, 98, 186, 122], fill=(255, 255, 255, 255), width=20)
# keyhole
d.ellipse([116, 146, 140, 170], fill=(88, 101, 242, 255))
d.rectangle([123, 160, 133, 190], fill=(88, 101, 242, 255))

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
img.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("wrote", out)
