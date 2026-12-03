from PIL import Image, ImageDraw, ImageFont
import glob
src=sorted(glob.glob("hero_source/*.webp")+glob.glob("hero_source/*.png")+glob.glob("hero_source/*.jpg"))
img=Image.open(src[0]).convert("RGB")
W,H=1200,630
img=img.resize((W,H))
# gradient scrim top
overlay=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(overlay)
for y in range(300):
    a=int(235*(1-y/300)); d.line([(0,y),(W,y)], fill=(17,24,39,a))
img=Image.alpha_composite(img.convert("RGBA"), overlay); d=ImageDraw.Draw(img)
def font(sz, bold=True):
    p="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, sz)
lines=open("hero-headline.txt").read().strip().split("\n")
y=28
for i,ln in enumerate(lines):
    sz=44 if i==0 else 22
    f=font(sz, bold=(i==0))
    while d.textlength(ln, font=f) > W-72 and sz>12:
        sz-=2; f=font(sz, bold=(i==0))
    d.text((36,y), ln, font=f, fill=(255,255,255,255) if i==0 else (209,213,219,255)); y+= 58 if i==0 else 32
img.convert("RGB").save("hero.png")
print("hero saved", img.size)
