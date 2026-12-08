"""Build synthetic UI walkthroughs for the README (not screen captures)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "assets"
try:
    FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    def font(n): return ImageFont.truetype(FONT, n)
except OSError:
    def font(n): return ImageFont.load_default()


def frame(title):
    image = Image.new("RGB", (820, 430), "#1d192b")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((22, 22, 798, 406), 22, fill="#332a48")
    draw.text((53, 54), "◈  MNEMOS 3.0  /  MEMORY STUDIO", fill="#c9a9e9", font=font(17))
    draw.text((53, 103), title, fill="#fff", font=font(29))
    return image, draw


def capture():
    frames=[]
    words=["O", "O servidor", "O servidor usa", "O servidor usa firewall", "O servidor usa firewall nftables."]
    for index, word in enumerate(words + [words[-1]]):
        im,d=frame("Capture o que importa")
        d.rounded_rectangle((52,165,766,262),10,fill="#f7f3fa")
        d.text((77,193),word,fill="#453651",font=font(23))
        d.rounded_rectangle((52,290,314,353),10,fill="#c9a9e9")
        d.text((76,311),"SALVAR MEMÓRIA  →",fill="#2d1c3d",font=font(17))
        if index==5:d.text((377,310),"● Salva em SQLite",fill="#d9c6ec",font=font(18))
        frames.append(im)
    frames[0].save(OUT/'capture.gif',save_all=True,append_images=frames[1:],duration=[380]*4+[600,950],loop=0,optimize=True)


def recall():
    frames=[]
    for stage in range(5):
        im,d=frame("Entenda cada resultado")
        d.rounded_rectangle((52,158,767,213),10,fill="#f7f3fa")
        d.text((75,174),"Qual firewall protege o servidor?",fill="#453651",font=font(21))
        if stage>=1:
            d.rounded_rectangle((52,231,767,369),11,fill="#f7f3fa")
            d.text((77,250),"O servidor usa firewall nftables.",fill="#453651",font=font(20))
            labels=["VECTOR", "BM25", "RETENTION", "GRAPH"]
            for i in range(stage):
                x=76+i*173
                d.text((x,299),labels[i],fill="#815caa",font=font(12))
                d.rounded_rectangle((x,323,x+128,336),6,fill="#c9a9e9")
        frames.append(im)
    frames[0].save(OUT/'recall.gif',save_all=True,append_images=frames[1:],duration=[480,360,360,360,1100],loop=0,optimize=True)


if __name__ == '__main__':
    capture();recall();print('GIFs ilustrativos gerados')
