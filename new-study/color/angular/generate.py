"""Cubic interpolation of the CIE rotation term as a function of angular cosine."""
from math import acos, cos, degrees, exp, pi, sin
from pathlib import Path

cells=1024
def rotation(x):
    return sin(pi/3*exp(-(degrees(acos(x))/25)**2))
rows=[]
for i in range(cells):
    angles=[(k+.5)*pi/4 for k in range(4)]
    values=[rotation(-1+(2*i+1+cos(a))/cells) for a in angles]
    c=[sum(v*cos(k*a) for v,a in zip(values,angles))/2 for k in range(4)]
    rows.append([c[0]/2-c[2],c[1]-3*c[3],2*c[2],4*c[3]])
with Path(__file__).with_name('rotation.inc').open('w') as f:
    print('static const double rotations[1024][4] = {',file=f)
    for row in rows:print('{'+','.join(v.hex() for v in row)+'},',file=f)
    print('};',file=f)
