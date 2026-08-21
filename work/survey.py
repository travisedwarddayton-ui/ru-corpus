import glob, json, subprocess, os
from PIL import Image
import numpy as np

def ocr(img, psm=7, lang='eng'):
    p = '/tmp/_o.png'; img.save(p)
    r = subprocess.run(['tesseract', p, '-', '-l', lang, '--psm', str(psm)],
                       capture_output=True, text=True)
    return r.stdout.strip()

rows = []
for f in sorted(glob.glob('raw/*.PNG')):
    im = Image.open(f)
    w, h = im.size
    name = ocr(im.crop((180, 190, 1160, 340)))
    clock = ocr(im.crop((100, 60, 400, 140)), psm=7)
    # theme fingerprint: header band background (avoid text) - sample right of icons
    a = np.array(im.convert('RGB'))
    hdr = a[20:120, 400:900].reshape(-1, 3)          # status bar bg
    theme = tuple(int(x) for x in np.median(hdr, axis=0))
    rows.append(dict(file=os.path.basename(f), size=[w, h], header_raw=name,
                     clock_raw=clock, theme=theme))
    print(os.path.basename(f), '|', name, '|', clock, '|', theme, flush=True)
json.dump(rows, open('work/survey.json', 'w'), indent=1, ensure_ascii=False)
