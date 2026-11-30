"""Sélection géométrique contrôlée visuellement sur le plan 1162 x 869."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

def selection(size, path):
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    if list(size)!=data['reference_size']:
        raise ValueError('Le tracé manuel exige le cadrage 1162 x 869 pixels.')
    mask=Image.new('L',size,0)
    d=ImageDraw.Draw(mask)
    for shape in data['shapes']:
        code=shape['class']; typ=shape['type']; xy=shape['xy']
        if typ=='line': d.line([tuple(p) for p in xy],fill=code,width=shape['width'],joint='curve')
        elif typ=='ring': d.rounded_rectangle(xy,radius=shape['radius'],outline=code,width=shape['width'])
        elif typ=='rect': d.rectangle(xy,fill=code)
        elif typ=='ellipse': d.ellipse(xy,fill=code)
        elif typ=='polygon': d.polygon([tuple(p) for p in xy],fill=code)
    return np.array(mask)

def render_selection(im,labels):
    a=np.zeros((im.height,im.width,4),dtype='uint8')
    a[labels==1]=(20,130,245,115)
    a[labels==2]=(240,55,55,105)
    a[labels==3]=(45,180,80,75)
    return Image.alpha_composite(im.convert('RGBA'),Image.fromarray(a)).convert('RGB')
