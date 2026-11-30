#!/usr/bin/env python3
"""Plan OCP : segmentation indicative, grille métrique et corrections locales.
Python 3.10+, Pillow, numpy. Aucun service distant ni modèle à télécharger.
"""
from pathlib import Path
import argparse
import base64
import csv
import io
import json
from collections import deque
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from selection_geometrique import selection, render_selection

ROOT = Path(__file__).resolve().parent
NAMES = {0: 'indetermine', 1: 'voie', 2: 'obstacle', 3: 'espace_libre', 4: 'sortie'}
COLORS = {0: '#ffb000', 1: '#248bd2', 2: '#e64848', 3: '#56b870', 4: '#9945dd'}
COLS, ROWS = 80, 70


def components(mask, minimum):
    """Composantes connexes 4-voisins, sans dépendance OpenCV."""
    seen = np.zeros_like(mask)
    result = np.zeros_like(mask)
    h, w = mask.shape
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        q = deque([(int(y), int(x))])
        seen[y, x] = True
        points = []
        while q:
            yy, xx = q.popleft()
            points.append((yy, xx))
            for ny, nx in ((yy-1, xx), (yy+1, xx), (yy, xx-1), (yy, xx+1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        if len(points) >= minimum:
            ys, xs = zip(*points)
            result[ys, xs] = True
    return result


def morph(mask, operation, size=3):
    im = Image.fromarray(mask.astype('uint8') * 255)
    f = ImageFilter.MaxFilter if operation == 'dilate' else ImageFilter.MinFilter
    return np.asarray(im.filter(f(size))) > 0


def detect_crop(im):
    """Cherche les pointillés rouges ; ignore le petit échantillon de légende."""
    p = np.asarray(im.convert('RGB')).astype(float)
    red = (p[:,:,0] > 140) & (p[:,:,0] > 1.55*p[:,:,1]) & (p[:,:,0] > 1.55*p[:,:,2])
    ys = np.flatnonzero(red.sum(axis=1) > im.width * .12)
    if len(ys) < 2 or ys[-1]-ys[0] < im.height*.4:
        raise ValueError('Limite rouge introuvable : fournir --crop gauche haut droite bas.')
    top, bottom = int(ys[0]), int(ys[-1])+1
    xs = np.flatnonzero(red[top:bottom].sum(axis=0) > (bottom-top)*.12)
    if len(xs) < 2:
        raise ValueError('Limites verticales introuvables : utiliser --crop.')
    return [int(xs[0]), top, int(xs[-1])+1, bottom]


def segment(im):
    p = np.asarray(im).astype(float)
    r, g, b = p[:,:,0], p[:,:,1], p[:,:,2]
    lo, hi = p.min(axis=2), p.max(axis=2)
    gray = p.mean(axis=2)
    # Chaussées grises continues. Les grandes toitures grises restent un risque.
    road = (hi-lo < 19) & (gray > 100) & (gray < 172)
    road = morph(morph(road, 'dilate'), 'erode')
    road = components(road, max(120, int(im.width*im.height*.00015)))
    # Végétation : espace libre apparent, sans présomption d'accessibilité.
    green = (g > r*1.04) & (g > b*1.18) & (g > 65)
    water = (g > r*1.22) & (b > r*1.15) & (g > 55)
    beige = (r > 165) & (g > 155) & (b > 125) & (r-b > 8) & (r-b < 75) & (abs(r-g) < 32)
    neutral = (hi-lo < 32) & (gray > 75) & (gray < 225)
    purple = (r > g*1.06) & (b > g*1.02) & (r > 100)
    # Les cours beige sont volontairement incluses dans les obstacles candidats.
    obstacle = (beige | neutral | purple | water) & ~road & ~green
    labels = np.zeros(gray.shape, dtype='uint8')
    labels[green] = 3
    labels[road] = 1
    labels[obstacle] = 2
    return labels


def apply_polygons(labels, corrections):
    """Polygones dans le repère métrique du cadrage, origine en haut à gauche."""
    h, w = labels.shape
    for poly in corrections.get('polygons', []):
        code = int(poly['class'])
        if code not in (0,1,2,3):
            raise ValueError('Classe de polygone invalide')
        points = poly['points_m']
        if len(points) < 3 or any(not (0 <= x <= 400 and 0 <= y <= 350) for x,y in points):
            raise ValueError('Polygone invalide (coordonnées en mètres).')
        mask = Image.new('L', (w,h))
        ImageDraw.Draw(mask).polygon([(x*w/400, y*h/350) for x,y in points], fill=255)
        labels[np.asarray(mask)>0] = code


def aggregate(labels, corrections):
    h, w = labels.shape
    xe = np.rint(np.linspace(0,w,COLS+1)).astype(int)
    ye = np.rint(np.linspace(0,h,ROWS+1)).astype(int)
    fractions = np.zeros((ROWS,COLS,4))
    grid = np.zeros((ROWS,COLS), dtype='uint8')
    for row in range(ROWS):
        for col in range(COLS):
            patch = labels[ye[row]:ye[row+1],xe[col]:xe[col+1]]
            f = np.bincount(patch.ravel(), minlength=4)/patch.size
            fractions[row,col] = f
            # Priorité aux obstacles ; une cellule mixte n'est pas une voie garantie.
            if f[2] >= .15:
                grid[row,col] = 2
            elif f[1] >= .55 and f[2] < .05:
                grid[row,col] = 1
            elif f[3] >= .60 and f[2] < .05:
                grid[row,col] = 3
    for key, code in corrections.get('cells', {}).items():
        row,col = map(int,key.split(','))
        if not (0 <= row < ROWS and 0 <= col < COLS and code in NAMES):
            raise ValueError(f'Correction invalide : {key}={code}')
        grid[row,col] = code
    for row,col in corrections.get('exits', []):
        if row != 0 or not 0 <= col < COLS:
            raise ValueError('Les sorties doivent être sur le bord supérieur.')
        grid[row,col] = 4
    return grid, fractions


def render(im, grid=None):
    # Dessin à la résolution native : aucune réduction de l'image en 80 x 70.
    layer = Image.new('RGBA',im.size)
    d = ImageDraw.Draw(layer)
    w,h = im.size
    if grid is not None:
        for row in range(ROWS):
            for col in range(COLS):
                color = COLORS[1 if grid[row,col] == 4 else int(grid[row,col])]
                rgb = tuple(bytes.fromhex(color[1:]))
                d.rectangle((col*w/COLS,row*h/ROWS,(col+1)*w/COLS,(row+1)*h/ROWS),fill=rgb+(48,))
    for col in range(COLS+1):
        x = min(w-1, round(col*w/COLS))
        d.line((x,0,x,h-1),fill=(15,45,60,135 if col%5==0 else 65),width=1)
    for row in range(ROWS+1):
        y = min(h-1, round(row*h/ROWS))
        d.line((0,y,w-1,y),fill=(15,45,60,135 if row%5==0 else 65),width=1)
    return Image.alpha_composite(im.convert('RGBA'),layer).convert('RGB')


def export(im, labels, grid, fractions, out, crop, corrections):
    out.mkdir(parents=True,exist_ok=True)
    im.save(out/'plan_recadre.png')
    render(im).save(out/'plan_quadrille.png')
    render(im,grid).save(out/'classification.png')
    Image.fromarray(labels).save(out/'classes_pixels.png')
    render_selection(im,labels).save(out/'selection_chemins_obstacles.png')
    for code,name in NAMES.items():
        if code == 4: continue
        Image.fromarray((labels==code).astype('uint8')*255).save(out/f'masque_{name}.png')
    np.savetxt(out/'matrice_80x70.csv',grid,fmt='%d',delimiter=';')
    np.savetxt(out/'sorties_matrice.csv',(grid==4).astype(int),fmt='%d',delimiter=';')
    np.savetxt(out/'corrections_cellules.csv',np.array([[corrections.get('cells',{}).get(f'{r},{c}',-1) for c in range(COLS)] for r in range(ROWS)]),fmt='%d',delimiter=';')
    with (out/'cellules.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(['ligne','colonne','x_centre_m','y_centre_m','classe','nom','fraction_indetermine','fraction_voie','fraction_obstacle','fraction_libre','correction_manuelle'])
        for r in range(ROWS):
            for c in range(COLS):
                writer.writerow([r,c,c*5+2.5,r*5+2.5,int(grid[r,c]),NAMES[int(grid[r,c])],*[round(float(v),5) for v in fractions[r,c]],int(f'{r},{c}' in corrections.get('cells',{}))])
    info={'crop_pixels_exclusif':crop,'site_m':[400,350],'cellule_m':5,'colonnes':80,'lignes':70,'origine':'coin supérieur gauche ; x vers droite, y vers bas','classes':NAMES,'effectifs':{NAMES[k]:int((grid==k).sum()) for k in NAMES},'hypothese':'Le rectangle recadré correspond à 400 x 350 m ; aucune validation topographique.','seuils':{'obstacle_min':.15,'voie_min':.55,'libre_min':.60,'obstacle_max_voie_libre':.05},'sorties_matrice':{'code':4,'cellules_ligne_colonne':corrections.get('exits', []),'statut':'Position proposée au passage nord visible ; à valider sur site. Aucun symbole ajouté au plan.'}, 'masques':'Les polygones modifient les masques pixels ; les corrections de cellules modifient uniquement la matrice.','mode':'Sélection géométrique manuelle si selection_manuelle.json est présent ; sinon couleurs', 'validation':'Classification indicative à contrôler avant usage ; aucune garantie de traversabilité.'}
    (out/'metadonnees.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf-8')
    # SVG autonome : image native incorporée et grille vectorielle zoomable.
    buf=io.BytesIO(); im.save(buf,format='PNG')
    data=base64.b64encode(buf.getvalue()).decode('ascii')
    w,h=im.size
    lines=[]
    for c in range(COLS+1):
        lines.append(f'<path d="M {c*w/COLS} 0 V {h}" opacity="{.55 if c%5==0 else .25}"/>')
    for r in range(ROWS+1):
        lines.append(f'<path d="M 0 {r*h/ROWS} H {w}" opacity="{.55 if r%5==0 else .25}"/>')
    (out/'plan_quadrille.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}"><image width="{w}" height="{h}" href="data:image/png;base64,{data}"/><g stroke="#153b48" stroke-width="0.6">{"".join(lines)}</g></svg>',encoding='utf-8')


def editor(im, labels, corrections, save):
    import tkinter as tk
    from tkinter import ttk
    from PIL import ImageTk
    root=tk.Tk(); root.title('OCP — correction des cellules 5 m')
    chosen=tk.IntVar(value=2)
    show_classes=tk.BooleanVar(value=False)
    bar=ttk.Frame(root); bar.pack(fill='x')
    for k,v in NAMES.items():
        if k == 4: continue
        ttk.Radiobutton(bar,text=f'{k} : {v}',value=k,variable=chosen).pack(side='left')
    ttk.Label(root,text='Clic gauche : appliquer la classe ; clic droit : rétablir le résultat automatique. Enregistrer pour exporter.').pack()
    scale=min(1,1200/im.width,760/im.height)
    size=(round(im.width*scale),round(im.height*scale))
    canvas=tk.Canvas(root,width=size[0],height=size[1]); canvas.pack()
    status=ttk.Label(root); status.pack()
    def redraw():
        grid,_=aggregate(labels,corrections)
        preview=(render(im,grid) if show_classes.get() else render_selection(im,labels)).resize(size,Image.Resampling.LANCZOS)
        canvas.photo=ImageTk.PhotoImage(preview)
        canvas.delete('all'); canvas.create_image(0,0,anchor='nw',image=canvas.photo)
    def click(event,undo=False):
        c=int(event.x/size[0]*COLS); r=int(event.y/size[1]*ROWS)
        if 0<=r<ROWS and 0<=c<COLS:
            key=f'{r},{c}'
            if undo: corrections['cells'].pop(key,None)
            else: corrections['cells'][key]=chosen.get()
            show_classes.set(True)
            status.config(text=f'Ligne {r}, colonne {c} — modification non enregistrée')
            redraw()
    def persist():
        save(); status.config(text='Corrections enregistrées et exports régénérés.')
    ttk.Checkbutton(root,text='Afficher les couleurs de classification',variable=show_classes,command=redraw).pack()
    canvas.bind('<Button-1>',click)
    canvas.bind('<Button-3>',lambda e:click(e,True))
    ttk.Button(root,text='Enregistrer et exporter',command=persist).pack()
    def close():
        from tkinter import messagebox
        answer=messagebox.askyesnocancel('Fermer','Enregistrer les corrections avant de fermer ?')
        if answer is None: return
        if answer: persist()
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    redraw(); root.mainloop()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',nargs='?',type=Path,default=(ROOT/'plan_nettoye.png' if (ROOT/'plan_nettoye.png').exists() else ROOT/'plan_source.png'))
    parser.add_argument('--output',type=Path,default=ROOT/'sorties')
    parser.add_argument('--crop',nargs=4,type=int,metavar=('GAUCHE','HAUT','DROITE','BAS'))
    parser.add_argument('--corrections',type=Path,default=ROOT/'corrections.json')
    parser.add_argument('--edit',action='store_true',help='Ouvrir la correction manuelle au clic')
    args=parser.parse_args()
    source=Image.open(args.image).convert('RGB')
    crop=args.crop or detect_crop(source)
    l,t,r,b=crop
    if not (0<=l<r<=source.width and 0<=t<b<=source.height and r-l>=COLS and b-t>=ROWS):
        parser.error('Cadrage invalide ou image trop petite pour 80 x 70 cellules.')
    im=source.crop(crop)
    corrections=json.loads(args.corrections.read_text(encoding='utf-8')) if args.corrections.exists() else {'cells':{},'polygons':[]}
    corrections.setdefault('cells',{})
    if corrections.get('crop_pixels',crop)!=crop:
        parser.error('Les corrections correspondent à un autre cadrage. Utiliser un autre fichier --corrections.')
    corrections['crop_pixels']=crop
    if 'exits' not in corrections:
        corrections['exits']=[[0,19],[0,20]]
    manual_path=ROOT/'selection_manuelle.json'
    labels=selection(im.size,manual_path) if manual_path.exists() else segment(im)
    apply_polygons(labels,corrections)
    def save():
        grid,fractions=aggregate(labels,corrections)
        export(im,labels,grid,fractions,args.output,crop,corrections)
        args.corrections.parent.mkdir(parents=True,exist_ok=True)
        args.corrections.write_text(json.dumps(corrections,indent=2,ensure_ascii=False),encoding='utf-8')
    save()
    print(f'Cadrage : {crop}. Exports : {args.output.resolve()}')
    if args.edit: editor(im,labels,corrections,save)


if __name__=='__main__':
    main()

