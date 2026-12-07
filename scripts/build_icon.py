from pathlib import Path
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parents[1];assets=root/'assets';assets.mkdir(exist_ok=True)
im=Image.new('RGBA',(1024,1024));mask=Image.new('L',im.size);ImageDraw.Draw(mask).rounded_rectangle((32,32,992,992),radius=232,fill=255)
d=ImageDraw.Draw(im)
for y in range(1024):
 t=y/1024;d.line((0,y,1024,y),fill=(int(119-38*t),int(160-53*t),int(255-19*t),255))
im.putalpha(mask);d=ImageDraw.Draw(im)
d.ellipse((212,224,812,824),fill='#315cba');d.ellipse((212,200,812,800),fill='#f1f6ff')
d.rounded_rectangle((340,380,596,620),radius=44,fill='#5b86ec');d.polygon([(592,445),(700,390),(700,610),(592,555)],fill='#5b86ec')
d.ellipse((660,660,884,884),fill='#ffffff');d.ellipse((677,677,867,867),fill='#e3f8ef');d.polygon([(747,724),(747,820),(819,772)],fill='#299b7c')
im.resize((256,256),Image.Resampling.LANCZOS).save(assets/'icon.png');im.save(assets/'icon.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
(assets/'icon.svg').write_text('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><defs><linearGradient id="a" x2=".7" y2="1"><stop stop-color="#77a0ff"/><stop offset="1" stop-color="#516bec"/></linearGradient></defs><rect x="8" y="8" width="240" height="240" rx="58" fill="url(#a)"/><circle cx="128" cy="131" r="75" fill="#315cba"/><circle cx="128" cy="125" r="75" fill="#f1f6ff"/><rect x="85" y="95" width="64" height="60" rx="11" fill="#5b86ec"/><path d="m148 111 27-14v56l-27-14" fill="#5b86ec"/><circle cx="193" cy="193" r="28" fill="#fff"/><circle cx="193" cy="193" r="24" fill="#e3f8ef"/><path d="M187 181v24l18-12" fill="#299b7c"/></svg>''',encoding='utf-8')
