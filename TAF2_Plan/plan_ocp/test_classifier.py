import tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import classifier_plan as m

source=Image.open(m.ROOT/'plan_source.png').convert('RGB')
crop=m.detect_crop(source)
assert crop==[14,143,1176,1012],crop
saved=Image.open(m.ROOT/'sorties/plan_recadre.png')
assert np.array_equal(np.asarray(source.crop(crop)),np.asarray(saved))
grid=np.loadtxt(m.ROOT/'sorties/matrice_80x70.csv',delimiter=';',dtype=int)
assert grid.shape==(70,80) and set(np.unique(grid))<=set(m.NAMES)
# Une cellule à 20 % d'obstacle doit rester obstacle malgré 80 % de voie.
labels=np.ones((700,800),dtype='uint8')
labels[:2,:10]=2
corr={'cells':{},'polygons':[]}
g,f=m.aggregate(labels,corr)
assert g[0,0]==2 and g[0,1]==1
assert np.allclose(f.sum(axis=2),1)
corr['cells']['0,0']=3
g,f=m.aggregate(labels,corr)
assert g[0,0]==3 and f[0,0,2]==.2
# Un polygone modifie réellement les pixels avant l'agrégation.
corr['polygons']=[{'class':2,'points_m':[[20,20],[30,20],[30,30],[20,30]]}]
m.apply_polygons(labels,corr)
assert labels[50,50]==2 and labels[0,50]==1
# Contrôle de segmentation de couleurs représentatives.
pixels=np.empty((70,80,3),dtype='uint8'); pixels[:]=(140,140,140)
assert np.all(m.segment(Image.fromarray(pixels))==1)
pixels[:]=(225,215,190)
assert np.all(m.segment(Image.fromarray(pixels))==2)
print('OK : cadrage, conservation des pixels, grille, fractions, priorités et corrections.')
