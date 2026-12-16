"""Generate Skyfall PNG/ICO assets from the vector logo design (Pillow)."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))

def logo(size=512):
    scale = size / 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = Image.new("RGB", (1, size))
    top, mid, bot = (11, 16, 32), (27, 58, 140), (91, 140, 255)
    for y in range(size):
        t = y / max(size - 1, 1)
        grad.putpixel((0, y), lerp(top, mid, t / .55) if t < .55 else lerp(mid, bot, (t - .55) / .45))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [16*scale, 16*scale, 496*scale, 496*scale], radius=108*scale, fill=255)
    img.paste(grad.resize((size, size)), (0, 0), mask)
    d = ImageDraw.Draw(img, "RGBA")
    def p(x, y): return (x*scale, y*scale)
    d.line([p(70,70), p(300,300)], fill=(255,255,255,115), width=max(1, round(14*scale)))
    d.line([p(120,120), p(300,300)], fill=(255,255,255,178), width=max(1, round(20*scale)))
    cursor = [p(260,245), p(260,390), p(305,350), p(333,415), p(370,397), p(342,333), p(405,333)]
    d.polygon(cursor, fill=(255,255,255,255), outline=(210,225,255,255), width=max(1, round(5*scale)))
    star = [p(390,82), p(402,118), p(438,130), p(402,142), p(390,178), p(378,142), p(342,130), p(378,118)]
    d.polygon(star, fill=(255,214,120,255))
    for x, y, r, a in [(105,395,9,217), (150,430,6,178)]:
        d.ellipse([p(x-r,y-r), p(x+r,y+r)], fill=(255,255,255,a))
    return img

def main():
    ASSETS.mkdir(exist_ok=True)
    img = logo(512)
    img.save(ASSETS / "logo.png")
    img.resize((256, 256), Image.LANCZOS).save(ASSETS / "logo-256.png")
    img.save(ASSETS / "skyfall.ico", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    banner = Image.new("RGB", (1600, 800), (11, 16, 32))
    bd = ImageDraw.Draw(banner)
    for y in range(800):
        bd.line([(0,y),(1600,y)], fill=lerp((11,16,32),(27,58,140),y/800))
    banner.paste(img.resize((560,560), Image.LANCZOS), (120,120), img.resize((560,560), Image.LANCZOS))
    try:
        from PIL import ImageFont
        title = ImageFont.truetype("DejaVuSans-Bold.ttf", 150)
        sub = ImageFont.truetype("DejaVuSans.ttf", 52)
    except Exception:
        title = sub = None
    bd.text((760, 250), "Skyfall", fill="white", font=title)
    bd.text((765, 430), "Talk, it clicks.", fill=(190,210,255), font=sub)
    banner.save(ASSETS / "banner.png")
    print("assets generated in", ASSETS)

if __name__ == "__main__":
    main()
