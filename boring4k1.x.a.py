"""Boring! 1.x Engine by Kondo Solutions — unofficial fan recreation (NES-inspired graphics).

Original game: Super Mario Bros. (c) 1985 Nintendo. All credit for the original
game and its characters goes to Nintendo. Not affiliated with or endorsed by Nintendo.

Run:
    python -m pip install pygame-ce
    python boring_engine1.x_logo.py

Controls: arrows move, Z/Space jump, X run/fire.
          Down on a pipe mouth warps to the next clear pipe; P2 uses S.
          Player 2: WASD + F (jump) + G (fire).
          M toggles music. ESC returns to menu.
FILES = OFF: all visuals and sound are built in memory, no external artwork,
image imports, or runtime file lookups. Art direction references the NES Super Mario Bros. asset catalogue:
https://www.spriters-resource.com/nes/supermariobros/
Active artwork uses code-drawn NES-style approximations, not downloaded sprite sheets.
HUD imagery was recreated as code-native pixel masks from the supplied HUD
reference. It displays actual lives, time, score, coins and cumulative star,
power-up and death counts. The center box indicates current equipped power
(not an inventory or reserve-item system).
Music and game logic retain the supplied project's existing implementation.
Thunder Engine-inspired Python 2D runtime: Engine, Module, Actor/Component,
Transform, Camera, Scene, ResourceSystem, RenderSystem, AudioSystem and
PhysicsSystem. Architectural reference: https://github.com/thunder-engine/thunder
and https://docs.thunderengine.org/en/reference/engine.html (Thunder Engine,
Apache-2.0). This is an independent, game-specific reimplementation of the
relevant concepts, not a full port of the upstream C++/AngelScript engine.
No Thunder binaries, external graphics, or original Mario Forever music
are shipped.
Boring! 1.x Engine: built-in course editor. Edit tiles/enemies, drag to paint,
right-click erases, arrow keys/wheel scroll, Ctrl+Z/Y undo/redo, F5 playtest.
ESC returns to editor or the title. Courses remain in RAM unless explicitly saved. Ctrl+S / Save As writes
a .kengine course; Ctrl+O / Open restores one. KENGINE v1 is validated JSON
rather than executable code. FILES = OFF applies to art/audio resources;
course files are read/written only when requested in the editor.
F2 switches between Maker-style gameplay HUD and the beta HUD.

 All game resources are generated or decoded in RAM (FILES = OFF).
 The supplied main menu logo is embedded as compressed RGBA pixels.

"""
import math, array, random, sys, json, os, tempfile
from pathlib import Path
import pygame as pg

W, H, T, FPS = 256, 240, 16, 60

FILES = False
ENGINE = "Boring! 1.x Engine"
STUDIO = "Kondo Solutions"
TITLE = f"{ENGINE} by {STUDIO}"
CREDIT = "(C) AC KONDO 1999-2027"
NINTENDO_CREDIT = "Original game and characters: Nintendo"

# ---- SMB1 base physics -------------------------------------------------
WALK_ACCEL, RUN_ACCEL, SKID_DECEL = 0.09, 0.14, 0.34
WALK_MAX, RUN_MAX = 1.55, 2.65
GRAVITY, GRAVITY_WATER = 0.28, 0.08
JUMP_V, JUMP_CUT, MAX_FALL, SWIM_V = -6.2, -1.8, 7.0, -2.3
ENEMY_SPEED, SHELL_SPEED, STOMP_BOUNCE = 0.55, 4.0, -3.6
INV_FRAMES, TIME_TICK, START_TIME, LEVEL_W = 120, 24, 400, 212

pg.mixer.pre_init(22050, -16, 1, 512, allowedchanges=0)
pg.init()
screen = pg.display.set_mode((768, 720), pg.RESIZABLE)
pg.display.set_caption(TITLE)
s = pg.Surface((W, H))
clock = pg.time.Clock()
font = pg.font.Font(None, 13)

# Exhibition-era-inspired artwork, drawn from scratch with a small SNES-like palette.
PAL = {'K':(42,32,43),'R':(211,51,38),'r':(130,26,33),'H':(255,111,70),
       'B':(178,43,34),'b':(102,28,40),'S':(255,204,150),'s':(222,144,88),
       'W':(255,248,220),'D':(110,65,40),'Y':(255,210,62),'E':(56,52,66)}
SMALL = [
'    KKKKKK      ','   KHRRRRRK     ','  KHRRRRRRRK    ','  KRRRRRRRRRK   ',
'   KDDSSKSKKK   ','  KDSDSSKSSSK   ','  KDSDSSSSSSSK  ','   KDSSKKKKKK   ',
'    KSSSSSK     ','   KWBWWBKK     ','  KWWBRBBKWK    ','  KWWBYBBYKK    ',
'   KKRBBBK      ','    KBBBK       ','   KDK KDK      ','  KDDK KDDK     ']
BIG = [
'    KKKKKK      ','   KHRRRRRK     ','  KHRRRRRRRK    ','  KHRRRRRRRRK   ',
'  KRRRRRRRRRRK  ','   KDDSSKKKKK   ','   KDSDSSKSSK   ','  KDSDSSSKSSSK  ',
'  KDSDSSSSSSSK  ','   KDSSSKKKKKK  ','    KSSSSSSK    ','    KSSSSSK     ',
'   KKWRRWKK     ','  KWWBRRBWWK    ',' KWW WBRBWWWK   ',' KWW WBRBWWWK   ',
' KWWKBYBBYKWK   ','  KKKBRRBBKK    ','    KBRRBBK     ','    KBBBBBK     ',
'   KBBBKBBBK    ','   KBBK KBBK    ','   KBK  KBBK    ','  KDDK  KDDK    ',
' KDDK   KDDDK   ','KDDDK   KDDDDK  ','KKKKK   KKKKKK  ','                 ']
GOOMBA = ['     KKKKKK     ','   KKDDDDDDKK   ','  KDSSSSSSDDDK  ',' KDSSSSSSSSDDDK ',
'KDSDKKDDKKSDDDDK','KDSDWKDDKWSKDDDK','KDDDWKDDKWDDDDDK',' KDDDDDDDDDDDDK ',
'  KKKSSSSSKKKK  ','    KSSSSSK     ','  KDDK  KDDK    ',' KDDDK  KDDDDK  ',' KKKKK  KKKKKK  ']
def sprite(rows, pal=PAL):
    a=pg.Surface((max(map(len,rows)),len(rows)),pg.SRCALPHA)
    for y,row in enumerate(rows):
        for x,ch in enumerate(row):
            if ch in pal:a.set_at((x,y),pal[ch])
    return a
GREEN={**PAL,'R':(36,168,70),'r':(18,98,48),'H':(135,225,102),'B':(37,151,67),'b':(20,88,51)}
FIRE={**PAL,'R':(255,245,220),'r':(169,147,126),'H':(255,255,255)}
FIRE_GREEN={**GREEN,'R':(255,245,220),'r':(169,147,126),'H':(255,255,255)}
mario=sprite(SMALL)
luigi=sprite(SMALL,GREEN)
big_mario=sprite(BIG)
big_luigi=sprite(BIG,GREEN)
fire_mario=sprite(BIG,FIRE)
fire_luigi=sprite(BIG,FIRE_GREEN)
# User-supplied beta Goomba sprites; source sheet credits RandomTalkingBush
# (sprite rip) and its unnamed editor. Embedded in this single Python file.
BETA_GOOMBA_PALETTE=[(0, 0, 0, 0), (111, 0, 0, 255), (186, 37, 2, 255), (193, 59, 40, 255), (0, 0, 0, 255), (162, 86, 0, 255), (200, 108, 0, 255), (252, 216, 188, 255), (255, 255, 255, 255), (171, 171, 171, 255), (203, 97, 86, 255), (204, 69, 0, 255), (242, 146, 66, 255), (50, 50, 50, 255), (122, 122, 122, 255), (93, 82, 93, 255), (64, 0, 0, 255), (218, 119, 77, 255), (241, 174, 111, 255), (139, 97, 93, 255), (255, 144, 0, 255), (166, 114, 66, 255), (83, 70, 0, 255), (73, 142, 72, 255), (84, 91, 1, 255), (117, 155, 0, 255), (0, 255, 0, 255), (0, 160, 0, 255), (56, 148, 55, 255), (224, 255, 233, 255), (139, 122, 0, 255), (0, 118, 0, 255), (0, 72, 0, 255), (0, 13, 39, 255), (37, 0, 37, 255), (129, 63, 56, 255), (223, 164, 160, 255), (87, 49, 0, 255), (54, 28, 0, 255), (0, 255, 115, 255)]
BETA_GOOMBA_ROWS=(
    (
        (0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0),
        (0, 0, 0, 0, 1, 2, 3, 1, 1, 1, 4, 5, 0, 0, 0, 0),
        (0, 0, 4, 4, 1, 2, 4, 4, 4, 1, 6, 7, 5, 0, 0, 0),
        (0, 0, 2, 8, 4, 4, 9, 10, 10, 2, 11, 12, 2, 1, 0, 0),
        (0, 13, 8, 8, 9, 14, 8, 8, 8, 10, 2, 2, 2, 1, 0, 0),
        (15, 2, 8, 8, 16, 1, 9, 8, 8, 10, 2, 2, 2, 2, 1, 0),
        (0, 2, 2, 7, 7, 17, 8, 17, 17, 2, 2, 2, 2, 2, 1, 0),
        (0, 1, 11, 18, 5, 5, 5, 18, 18, 12, 11, 2, 2, 2, 19, 0),
        (0, 13, 20, 9, 5, 5, 5, 14, 14, 21, 20, 11, 22, 22, 0, 0),
        (0, 23, 1, 6, 20, 20, 20, 6, 6, 6, 24, 25, 26, 27, 28, 29),
        (0, 0, 26, 16, 5, 20, 20, 20, 20, 30, 8, 26, 26, 27, 31, 0),
        (0, 13, 4, 31, 32, 4, 4, 4, 4, 32, 26, 26, 27, 4, 0, 0),
        (0, 0, 0, 33, 13, 13, 0, 0, 0, 0, 34, 34, 0, 0, 0, 0),
    ),
    (
        (0, 0, 0, 0, 0, 0, 16, 16, 16, 16, 0, 0, 0, 0, 0, 0),
        (0, 0, 0, 0, 1, 2, 2, 1, 1, 1, 4, 5, 0, 0, 0, 0),
        (0, 4, 4, 4, 3, 2, 4, 4, 4, 1, 6, 7, 5, 5, 0, 0),
        (0, 2, 9, 9, 4, 4, 9, 19, 19, 2, 11, 18, 2, 2, 35, 0),
        (13, 8, 8, 8, 9, 14, 8, 8, 8, 10, 2, 2, 2, 2, 1, 0),
        (2, 8, 8, 8, 7, 36, 8, 8, 8, 10, 2, 2, 2, 2, 2, 1),
        (2, 2, 8, 8, 1, 3, 9, 17, 17, 2, 2, 2, 2, 2, 2, 1),
        (1, 11, 18, 18, 6, 6, 6, 18, 18, 11, 11, 2, 2, 2, 2, 35),
        (13, 20, 9, 9, 5, 5, 5, 9, 9, 21, 20, 11, 5, 5, 22, 0),
        (32, 5, 6, 6, 20, 20, 20, 6, 6, 5, 30, 30, 27, 27, 27, 23),
        (29, 27, 1, 1, 5, 20, 20, 20, 20, 30, 8, 26, 26, 26, 27, 31),
        (15, 32, 31, 31, 32, 37, 38, 16, 16, 31, 39, 26, 27, 27, 4, 0),
        (0, 0, 4, 4, 4, 4, 0, 0, 0, 13, 4, 4, 0, 0, 0, 0),
    ),
)
def plot_beta_goomba(rows):
    surface=pg.Surface((16,13),pg.SRCALPHA)
    for y,line in enumerate(rows):
        for x,index in enumerate(line):
            if index:
                surface.set_at((math.floor(x),math.floor(y)),BETA_GOOMBA_PALETTE[index])
    return surface
GOOMBA_WALK=tuple(plot_beta_goomba(rows) for rows in BETA_GOOMBA_ROWS)
GOOMBA_RIGHT=tuple(pg.transform.flip(im,True,False) for im in GOOMBA_WALK)
goomba=GOOMBA_WALK[0]
def draw_beta_goomba(target,x,y,tick,velocity):
    # 8 walking steps per second; sine selects alternating foot poses.
    phase=math.sin(math.tau*(tick/15.0))
    frame=int(phase<0)
    bank=GOOMBA_RIGHT if velocity>0 else GOOMBA_WALK
    target.blit(bank[frame],(math.floor(x),math.floor(y)))

PLAYER_ART={(0,False):mario,(0,True):luigi,(1,False):big_mario,(1,True):big_luigi,(2,False):fire_mario,(2,True):fire_luigi}
def player_art(p):
    im=PLAYER_ART[(p.power,bool(p.luigi))]
    im=pg.transform.scale(im,(16,30 if p.power else 16))
    return pg.transform.flip(im,p.face<0,False)
KOOPA_PALETTE={'K':(39,42,48),'G':(72,166,69),'g':(29,101,64),'H':(166,230,112),'Y':(255,218,121),'D':(203,139,63),'W':(255,250,221),'E':(55,46,49)}
KOOPA=['       KKKK     ','      KYWWKK    ','      KYWEWKK   ','      KYWWYYK   ',
'  KKKKKYYYYYK   ',' KHHGGKYYYYK    ','KHGgHHGKYYK     ','KHGHHGGKYYK     ',
'KGGGGGGKYDK     ',' KGGGGKYYDK     ','  KKKKYYYYK     ','   KYYK KYK     ','  KDDK  KDDK    ']
SHELL=['                ','                ','                ','     KKKKK      ','   KKHHGGGKK    ',
'  KHGGHGGGGGK   ',' KHGgGGgGGGGGK  ',' KGGGGGGGGGGGK  ',' KGGgGGgGGGGGK  ',
' KKKKKKKKKKKKK  ',' KYYYYYYYYYYYK  ','  KKKKKKKKKKK   ','                ']
koopa=sprite(KOOPA,KOOPA_PALETTE)
shell=sprite(SHELL,KOOPA_PALETTE)

# Flash-era art bank: sharp outlines, high-contrast 16-pixel silhouettes,
# saturated colors, and separate theme-specific enemy palettes.
FLASH_PALETTE = {'K':(32,22,22),'A':(112,44,14),'B':(205,84,21),
    'H':(255,174,70),'S':(255,211,149),'W':(255,255,236),'E':(24,26,32),
    'R':(232,40,22),'r':(141,16,18),'U':(43,82,192),'u':(23,41,112),
    'G':(50,186,43),'g':(15,104,37),'L':(166,245,73),'Y':(255,218,44),
    'C':(225,243,255),'c':(84,164,229)}
FLASH_GOOMBA=(
    '     KKKKKK     ',
    '   KKHHBBBAKK   ',
    '  KHBBBBBBAAAK  ',
    ' KHBBBBBBBBBAAK ',
    'KHBBKKBBKKBBBAAK',
    'KBBKWWKKWWKBBBAK',
    'KBBWWEKKEWWBBBAK',
    ' KABB E  E BBAK ',
    '  KKKKSSSSKKKK  ',
    '     KSSSSK     ',
    '   KKSSSSSSKK   ',
    ' KAAAKKKKAAAKK  ',
    ' KKKKK  KKKKKK  ')
FLASH_BLUE={**FLASH_PALETTE,'A':(20,51,114),'B':(42,122,202),
            'H':(122,226,248),'S':(174,226,246)}
def flash_frames(rows,palette):
    base=sprite(rows,palette)
    second=base.copy()
    # Alternate foot poses without changing the 16x13 world collision box.
    foot=base.subsurface((0,10,16,3)).copy()
    second.fill((0,0,0,0),(0,10,16,3))
    second.blit(pg.transform.flip(foot,True,False),(0,10))
    return base,second
FLASH_PALETTE.update({'K':(107,55,0),'A':(107,55,0),'B':(181,82,16),'H':(181,82,16),'S':(252,188,112),'W':(255,255,255),'E':(0,0,0),'R':(216,40,0),'r':(107,55,0),'G':(0,128,0),'g':(0,80,0),'L':(128,208,16),'Y':(252,188,112)})
FLASH_BLUE={**FLASH_PALETTE,'A':(0,40,128),'B':(0,88,248),'H':(0,88,248),'S':(92,148,252),'K':(0,40,128)}
FLASH_GOOMBAS=flash_frames(FLASH_GOOMBA,FLASH_PALETTE)
FLASH_GOOMBAS_BLUE=flash_frames(FLASH_GOOMBA,FLASH_BLUE)
def draw_flash_goomba(target,x,y,tick,velocity,theme):
    bank=FLASH_GOOMBAS_BLUE if theme=='underground' else FLASH_GOOMBAS
    target.blit(bank[(tick//6)%2 if velocity else 0],(x,y))
FLASH_PLAYER={**PAL,'K':(29,20,24),'R':(233,36,27),'r':(136,21,22),'H':(255,94,46),
              'B':(32,77,205),'b':(19,39,112),'W':(255,248,220),'D':(111,50,14),'Y':(255,217,52)}
FLASH_LUIGI={**FLASH_PLAYER,'R':(36,201,39),'r':(14,101,25),'H':(138,247,81)}
FLASH_FIRE={**FLASH_PLAYER,'R':(255,248,231),'H':(255,255,255),'B':(231,37,23)}
FLASH_FIRE_L={**FLASH_LUIGI,'R':(255,248,231),'H':(255,255,255),'B':(35,173,47)}
# Player art reference: https://www.spriters-resource.com/nes/supermariobros/asset/50365/
# Sheet uploaded by Superjustinbros; original characters Nintendo.
# Hand-drawn indexed masks, not extracted sheet pixels.
NES_SMALL = ['   RRRRR        ', '  RRRRRRRRR     ', '  BBBSB S       ', ' BSBSSBSSS      ', ' BSBBSSBSSS     ', ' BBSSSSBBBB     ', '   SSSSSSS      ', '  BBRBBB        ', ' BBBRBBRBBB     ', 'BBBBRRRRBBBB    ', 'SSBRYRR YBSS    ', 'SSSRRRRRRSSS    ', 'SSRRRRRRRRSS    ', '  RRR  RRR      ', ' BBB    BBB     ', 'BBBB    BBBB    ']
NES_BIG = ['   RRRRR        ', '  RRRRRRRRR     ', '  BBBSB S       ', ' BSBSSBSSS      ', ' BSBBSSBSSS     ', ' BBSSSSBBBB     ', '   SSSSSSS      ', '   SSSSSS       ', '   BBBBBB       ', '  BBBRBBBB      ', ' BBBBRBBRBB     ', ' BBBBRBBRBBB    ', 'BBBBBRBBRBBBB   ', 'BBBBRRRRRBBBB   ', 'BBBRYRRRYRBBB   ', 'SSBRRRRRRRBSS   ', 'SSBRRRRRRRBSS   ', 'SSSRRRRRRRSSS   ', ' S RRRRRRR S    ', '   RRRRRRR      ', '   RRRRRRR      ', '   RRR RRR      ', '   RRR RRR      ', '   RRR RRR      ', '   RRR RRR      ', '   RRR RRR      ', '   RRR RRR      ', '  BBBB BBBB     ', ' BBBBB BBBBB    ', ' BBBBB BBBBB    ', 'BBBBBB BBBBBB   ', 'BBBBBB BBBBBB   ']
NES_PALETTES = ({'R':(181,49,32),'B':(107,109,0),'S':(255,204,112),'Y':(255,204,112)}, {'R':(255,255,255),'B':(0,128,0),'S':(255,204,112),'Y':(255,204,112)}, {'R':(255,255,255),'B':(181,49,32),'S':(255,204,112),'Y':(255,204,112)})
PLAYER_ART={}
NES_FRAMES={}
for power in range(3):
    for is_luigi in (False,True):
        key=(power,is_luigi)
        pal=NES_PALETTES[2 if power==2 else int(is_luigi)]
        rows=NES_BIG if power else NES_SMALL
        base=sprite(rows,pal)
        base=pg.transform.scale(base,(16,30 if power else 16))
        PLAYER_ART[key]=base
        poses=[base]
        for offset in (-2,2):
            pose=base.copy(); h=base.get_height(); cut=h-5
            feet=base.subsurface((0,cut,16,5)).copy()
            pose.fill((0,0,0,0),(0,cut,16,5))
            pose.blit(feet,(offset,cut)); poses.append(pose)
        jump=base.copy(); h=base.get_height()
        jump.fill((0,0,0,0),(0,h-4,16,4))
        pg.draw.rect(jump,pal['B'],(1,h-7,5,3)); pg.draw.rect(jump,pal['B'],(10,h-4,5,3))
        poses.append(jump)
        NES_FRAMES[key]=(tuple(poses),tuple(pg.transform.flip(im,True,False) for im in poses))
mario=PLAYER_ART[0,False]; luigi=PLAYER_ART[0,True]
big_mario=PLAYER_ART[1,False]; big_luigi=PLAYER_ART[1,True]
fire_mario=PLAYER_ART[2,False]; fire_luigi=PLAYER_ART[2,True]
def player_art(p):
    phase=math.floor(p.frame*max(0.15,min(abs(p.vx),3.0))/6) % 3
    pose=3 if not p.ground else phase if abs(p.vx)>.1 else 0
    return NES_FRAMES[(p.power,bool(p.luigi))][int(p.face<0)][pose]
FLASH_KOOPA={**KOOPA_PALETTE,'K':(28,26,18),'G':(39,185,36),'g':(13,102,28),'H':(151,240,58),'Y':(255,217,92),'D':(185,104,33)}
koopa=sprite(KOOPA,FLASH_KOOPA); shell=sprite(SHELL,FLASH_KOOPA)
FLASH_FISH=(
    '                ','        KKK     ','      KKRRYK    ','  KKKKRRRYYKK   ',
    ' KRRRRRRRRRWWK  ','KRRRRRRRRRRWEKK ',' KRRRYYYYRRWWK  ',' KRRYYWWYYYYYK  ',
    '  KYYYWWYYYYK   ','  KKKYYYYYKK    ','     KKKKK      ','     KRRK       ','      KK        ')
FLASH_BOSS=(
    '         KK      KK      ','         KYK    KYK      ','      KKKKGKKKKKKGK      ',
    '     KYGGGGGGGGGGGGK     ','    KYGGGGGGGGGGGGGK     ','    KYYWWKGGGGKWYKK      ',
    '    KYYWEKGGGGKEWK       ','   KYYYKKKGGGGKKYK       ','  KYYYYYYYYYYYYYYK       ',
    ' KYYYYYYYYYYYYYYYYK      ',' KYYYYKKKKKKYYYYYYK      ','  KKKKWWWWWWKKKKKK       ',
    '     KYYYYYYKGGGGK       ','     KYYYYYKGGGGGGK      ','     KSSSSKGGGLLGGK      ',
    '     KSSSSKGGLLLGGK      ','    KSSSSSKGLLLGGGK      ','    KSSSSSKGGGGGGGK      ',
    '   KYYYYYYKKGGGGGK       ','   KYYYYYKKKKKKKK        ','  KYYYKKK  KYYYK         ',
    ' KYYYYK    KYYYYK        ',' KKKKKK    KKKKKK        ','                         ')
FLASH_ITEMS={
 'mushroom':('    KKKKKKKK    ','   KRRWWRRRRK   ','  KRRWWWRRRRKK  ',' KRRRWWRRRRRRRK ',' KRRRRRRWWRRRRK ','KRRRRRRWWWWRRRRK','KWWRRRRWWWWRRRRK','KWWRRRRRWWRRRRRK',' KRRRRRRRRRRRRK ','  KKKKKKKKKKKK  ','    KSSSSSSK    ','    KSESESSK    ','    KSSSSSSK    ','    KSSSSSSK    ','     KKKKKK     '),
 'flower':('    KKKKKKKK    ','   KRRRRRRRRK   ','  KRYYYYYYYYRK  ',' KRYYWWWWWWYYRK ',' KRYYWEWWEWYYRK ',' KRYYWWWWWWYYRK ','  KRYYYYYYYYRK  ','   KRRRRRRRRK   ','    KKKKKKKK    ','      KGK       ','   KKKKGKKK     ','  KLLLGGGGGK    ','   KGGGGLLLK    ','     KGGGGK     ','      KKK       '),
 'star':('       KK       ','      KYYK      ','      KYYK      ','     KYYYYK     ',' KKKKYYYYYYKKKK ','KYYYYYYYYYYYYYYK',' KYYYYYYYYYYYYK ','  KYYYYYYYYYYK  ','   KYYEYYEYYK   ','   KYYYYYYYYK   ','  KYYYYYYYYYYK  ','  KY YYYYYY YK  ','  KYYKKYYKKYYK  ','  KKK  KK  KKK  ')}
FLASH_OBJECTS={k:sprite(v,FLASH_PALETTE) for k,v in FLASH_ITEMS.items()}
FLASH_OBJECTS['life']=sprite(FLASH_ITEMS['mushroom'],{**FLASH_PALETTE,'R':(40,192,37)})
FLASH_OBJECTS={k:pg.transform.scale(v,(16,16)) for k,v in FLASH_OBJECTS.items()}
flash_fish=sprite(FLASH_FISH,FLASH_PALETTE)
flash_boss=sprite(FLASH_BOSS,FLASH_PALETTE)

def backdrop(theme):
    im=pg.Surface((W,H))
    im.fill({'overworld':(92,148,252),'sky':(92,148,252),'water':(0,88,248),'castle':(0,0,0),'underground':(0,0,0)}[theme])
    return im
BACKDROPS={k:backdrop(k) for k in ('overworld','sky','water','castle','underground')}
class ResourceSystem:
    """Named memory resources only; no filesystem resource loaders."""
    def __init__(self):
        self.cache={}
    def get(self,key,factory):
        if key not in self.cache:self.cache[key]=factory()
        return self.cache[key]
    def clear(self):self.cache.clear()
RESOURCES=ResourceSystem()
TILE_CACHE=RESOURCES.get('tiles',dict)
def tile_art(k,theme):
    key=(k,theme)
    if key in TILE_CACHE:return TILE_CACHE[key]
    im=pg.Surface((16,16)); r=lambda c,x,y,w,h:pg.draw.rect(im,c,(x,y,w,h))
    dark=(0,0,0); underground=theme=='underground'; castle=theme=='castle'
    base=(0,88,248) if underground else (128,128,128) if castle else (200,76,12)
    light=(92,148,252) if underground else (188,188,188) if castle else (252,188,176)
    im.fill(dark)
    if k.startswith('pipe'):
        im.fill((0,128,0)); r((128,208,16),2 if k=='pipeL' else 0,0,5,16)
        r(dark,0 if k=='pipeL' else 15,0,1,16);r(dark,0,0,16,1);r(dark,0,5,16,1)
    elif k in ('?','M','star','life','used'):
        r(base if k=='used' else (252,152,56),1,1,14,14)
        for x,y in ((2,2),(13,2),(2,13),(13,13)):r(dark,x,y,1,1)
        if k!='used':
            for x,y,w,h in ((5,3,6,2),(9,5,2,3),(7,8,4,2),(7,12,2,2)):r(dark,x,y,w,h)
    elif k=='brick':
        for y in (0,8):
            for x in ((0,8) if y==0 else (-4,4,12)):
                r(base,x,y,7,7);r(light,x,y,7,1)
    else:
        r(base,1,1,14,14);r(light,1,1,14,2);r(light,1,3,2,12)
        if k=='ground':
            for x,y in ((5,5),(10,10),(3,12)):r(dark,x,y,3,1);r(light,x,y+1,3,1)
    TILE_CACHE[key]=im;return im

# Embedded crops from user-supplied reference sheet; no runtime asset files.
import base64 as _b85, zlib as _zl
_SHEET_DATA={'overworldground': ((16, 16), 'c$`g<?N3`(9LL`+#$?73rzVRpoN)>^E3_%x-rjqAZy`W&Y|spZ(F`}VSfEe0h4M5cYJ6D2Rwst3i(`r6w(`{5f;?^{+g=!xB__VuyT!lc<LPA~y!hmMa?bhu&iS45<#veahYgJH_!$*sw>6vccz8!YAiHabR2Y4zG5OdKsW7&uGPN6G{88EWF}AJP*#3h6=B9zU(@50v6D_J_b~Q%!6egaij6c@sUv&~&>Y{(ik6H4N-SUyykQw?@BVwt9Zq@Qm{1rZ&^U_xcGGqn#`tS2h{iO@HhI6wY(3K0}zv86#b{*;6AOmalbk2KdnQ;-m*-Bu{g%YpiWVnLM_Zk>nZzQs$@aepP^x4~ZjFX(wkK<2N(LP(pg?XKh8#-rWGVeQ%;FDfORV#2BuhWxj;nFYX==sXed-4&S?xXY@)$}w}AvL~9$F$1m!pDS?60+kMxvmDTcPh+9n($Y?jC|%4zVi<J`U$cZb!H-G_$_{xn_-!j(=Q>rjv+ZKXsJ0)w*Fn#N7^Wwt*j)1EDko(D!ql~euK}$9)9SR$aT80COWXpW)=nwu6KL+rp?W_ja4jP)+i+ES<5t2N;k0*Ge~$(@JaP+%!OU74hQ*O)UhVp+05uHM?G8>JxoeRx!vtxcR0X$N@LB`u@WkUxWey!GJo_*-0iF8+0PNKT{ul?vXzarkIl4~9kF-E4D7q6*LDy4s|n4fkdSzCH6(g)vzTpSV?^cIPnXyl53n{O&J^|5Op&R;J_-E=0g5r5{Gf-8sUR~SRZ_gt#(Kub-gL9=ZjKq0QnHO*qfAoS=aBz=A<2)uHROkz?ep@3ZvMLy<>|FftfUt!RmX$Ldj7r9&C~DNDJE(u#r>iegF?#3{kY6**m>Y@P3U62j>VYEcFR2aqMql!_VQ1zo&119xG(&qDtv`IQRTodX1o;3DX>f#D=kqP_SrSdSza$B{q~=hSr)zAJ?y77fo@}oe=Cz85ce7KiZ@rd7pb-Vm6RZ92w%7T{{in$M2G'), 'overworldbrick': ((16, 16), 'c$|IH%TE(Q90%~;R1TuVC<;nLV*<3h-EDVUc?BULNNm7vx7$*l5{-diEod;t1OyF&(S(r5BcKT)MnL4TEiJ{9@o2m#7rc`A!sj3GbvlKT67}%OZ+9}knauotGa>Pqb}(^f?1mj!Ojnu-9#akrdJ8g;m#D$&ST~-#tXOoIVpQ3TfGi-WhzL2i1<6>z$zfhLp)XI1!hIUN8)(CvTY&0dWBjs_ip<>-lsPPuwU<d;BJ+n!vrw9(!H3~1P^(YG&HbDI<u7<Fbl;H66cbeVI3XfT&J}j@cv+W&(Q*dTv0Ydl@M5+q7jq6Cs!NOskh3qkxBjhEK(TI)TQO$i;nF5xZLl4EWg_ktXHd8DbyQF8aojG^qo<HX@5!jH{7mYGRfjvp92zqZp!1X&O%@%RbJF9qWb09sk_eCC2<o$v(V#z!24+9bu}QcnB-2=DID|%HD%OYE@oD5LwejdW)(2bhs^bC*_Gqv^-i5V(FTRd-;LB($^?AgHj}Kb#WB4+@4|$<_1cYjgRKTr=s$^oIf<XzX@2}ZzyzP>(RG*DNt&#HAuvl;#$el7+lJ)S{iU?Qp)JhGhQ5A=N8;6p;8vK0PjrW~yTC<?b7$=~xRAlY2N2FG&EhJyqk?$e-mVf3)>L2M>za!eWs$|0b(;SKtH2D3j2XC&~Y29MIw4*m>6akA;lq!pux0`XV%!opAf8QS8#OpR2UP#P#{^tH6B^pQ1m@rP>R>VV_k@i+^xs~p}G0}&WmI_ReH#%7<VDc=7CzX0k+OsfA;*`X~E9h{EPotXH6skFwMZv+{IM1ZOYto{bPerRajq;fy-$&sSweVTf@dxQmEXM'), 'overworld?': ((16, 16), 'c$_toeN5D40LOn@t+fRurYUF>EYDuXtE~|6?%;PE2R{!%;GpBBcvGNkX*G9R79lOhR&G=R(<~?(2@>&kyxp6&UglOShHkbttEHq1b{u-gA)lW6QGa~)JbU(hzt8viKF{_3=kSkN@eUN>9m>P+C}PP|ta8gypt9&FBsft5?pkgSJr9%nx!hhx`bG)wXcZS*61mcDU`hBajTe9?AI=Lrg(`lRg$1{jfV-NRfl`j>B>wJx0o`heYlEfuN6VS(v9df=$-<WwzO`xi?)6yQwh-}59@XF*%VloZjDNC(CC5u#JyV6eP9kujj)gIkIM2$3Bah*HHGx*sCYlW!IIIohkZu+Ib+LSZEJ@r`0oQI82MU>LFCb&R$nPj8;LK1nca?;5u0EdfC)aS?nnBy%?VPCAa^9B3fjEh&lLox@JbY&}x$<!#@>+@c39IPLD13|QvPRHbzm1*uOZ2>EX8Hp?GpBR;=1?+wpNOFUEj_nA`<eM%$5dN3DGx|2ILZjR^(?#1bQIppsj{tTS4p^9p5=10p6RAkM)oCP*>n$s4YJr@%k^#@(;eCDSRK+=5Oig5$8F-D-rZd7v~Vyr9CxFcFUq1hWr^VpZ4{;P4>HiGW8PWIA7^D%pAsQ)YrK-6Q(5tF?Gj@y3$7wAHt*nc@m7w?TgZCoF6y)q{Lrc+;3(xrUz*5oA~{U-@2ugDGe?|n6c`A4jN(4|TzX&Tlag(iqwc2bm7Uz2C}yr-kAE<o<#B~yPGquO^b~a0i2s$T=Kr6dD@XKMPg{Y8gZda;jWXWBEPQqYz7Zq7;cR~TFrAceq4!j=IH{=FSM)}aQQ_+Yk+|N>#g_Fro%=Sg=<MnL>38vCt4yls-#1ptY+nx7&X`o+kk^f`bo|+wgQp>%>ZjJy^KzW{J7!hq8_MPPPcymHkw=>7|F7-}er;Fy`8}DrzI<->Da?=LFxy*9L)v}3m>h=va5A&!_7Jd_^V>-ipH-}3>Z3iFA|*V>YZz@(upcvFZ!$9aP9~Gh3gho)t78a9OEx2o8S48Fzim+IwJDgR!;zm(BsO{-36HK9M5!cc9wy<Djl{*Q5SoY961QwnNzg>{OzdXNX)^x;niqwL'), 'overworldused': ((16, 16), 'c$|Hb+fNfg6o*kCOcV-;r7bC?1=?;)mz82E(4{37H8oN8)@`XIy!c|`lZo+x_^8n!SWO6qUg%v&{U3jxnbxgD!o!!H%${$~nKS2`DWkrd!dYHMZD#|uLV{C&DWh5FQO`wDGNU-5^>JYnN4ptpIBj^Fq5pd+yqO+CLlx1~BWP<qI=X0at_t{NEaLUtO%z;1DCSbwbd6x$VM8ewNBM<-mKs7wqc}a(XThSQg>kM#@ad5k`zbey#u}dbY>++UI5k($&=<Ksa4-8^Mc{O_C3GlXWk*JO`VLm7Y?j~F!#w|>hJpWE^W#GIqf2+}DiW&MIJP`@k@QZG{}2r$a)tj7h98aWJYQdE3#ghgJob)2_D!H{ETN%=xZl<VPR9swSUfwA?X{?eCdDwSMid#(DEZ^p_(94WBtLMa|7>OqiP`J?0lobInuhS7U(uJWw_~~f)_dt3wy)1q4MFO4ka9{^{S_^Sw$giJ7Q^$fI*tArte;8{&Fxw4)~F{xO$kq^|0$mxWj&4-y$PSYzQ^JiRvm19Oc7Q3mT5+hbIVB2kUuwxQ$2w%>u!pFfRoHTnpqKbnpZ|m381zuaH>ie$Ik`4lZH_=myvMaMvUq|%_s3bGR*r>(Iu4CFwXi^m7Z5tM3htsAL5gE<sHI-wv3gjTZnpWILxQ;Be#a{=Bh=J=Ih9a;ZR%Yvx=|UIu6tXJ}WXls!2$rH;@TUBj|EKaM>YxrusM`x*f!Q1ngrRzx^HpjtK;uPLAMoVK2RfeY1c+kE{F?'), 'overworldstep': ((16, 16), 'c${^T?Qc_M7>9|8FALQbYPWMvdrrI4+O1vdVJj@-WeWNM*t*rNj4Hu}Xv7#4vKKWP6OEY=SJq7zgC=Ci1ev4lY}XFalK6-C4*=a(r$96@mrtKX4N*T_xt|aB^*q1(&U58>A3x2$%gt{ms20vjRtssW#i_qpFU?S0o?-R7&#9Cz@cpMB(&e%9c2AVw^XHh_Z?d*{M!0FoYGIn{(kHAIYfMRZZTTFxug_9Qjj_j6iJBTCv7M~v)2wAaVzS%E-CUYG*-3uQq-0$wq$IUW_sVn3y>o)0o_&P;9;`q!Z^rjX|L)RRR_5R5hc~+Uak!82$sTT;igA5dFw)J9;a*CkN%m?F6Kvd!-%tsgK1O?Yv67o$<?1+ha;KS(w~|d*T<woYvPZUaCDF=KayxU$T|8?%g5|ao^ch6_e#ZKCOTUsC=U#4{g;;>a{t)>@M3Ng6cMOCm^;=v%+$sH#Vw3Mj{3c`Zo!rWOEO+-uaYDS`O!iPKnM6oZJ7*7xEQt=j6zo;&2sS*5Pge;0bw=au|M+4D^YNhU&kTemwX>Y(Km3sCW~8@`Tlp00g$Y=mV&S=v$ZTzRfAK$lut{e)wv9?*l3$im!k_+^zmNzEp4{*UI;G#zSdZ7O($eG+eml2|)BIdY!?hXNyO@lUJKRoou#NfWExt)wVy7Kk9DIt-`b`9s20U&LrpqPr@1Rl?f9u+3{8pYNd;9?T6EVI%wvS6gPjm5D7hef3AAN@NFYc%7@dpSu*zqeG0bS=*cL&wd7p#>p@j}!~#8F3^@)+C1jF!_TYta6XsPzPF5Ay23K|XkG2%o)9=BWMO%JK#J0uC&#9z%8Eb?Fk1=EkeI&>IvCO+|A!Fr9Xcx=oyZ{S}%WHclScK_c2ri?#)~vr%}S`|xOn#87o~#Vyb<6b0W_8}Ge5$XmU;dBV9>>_QcH8<?8sKAKcR;#G8v#tmQ76r5t7;FistdFd#B0@)=Wo&'), 'overworldpipeL': ((16, 16), 'c$|IHOH)!|7zgl=p@1Ow+LVg0G2w92nS*dpYYfyjnORexLIgQ-5#pjY)lOwskS=njG&v$5;Pi?9J?BM<g|=n*z0d7`6j~z;6GPZKSw!|CfS5Fm@cua5IWxGN39+^h+szrIFL|WuJXXsS@P9NRTAxLtwSYnL+9w)_C(FoGXA!NsuykO7r(gnC)MB$GAagZ^Y{QLo(~Fg38+>2%h_r$b{|FcuHb7@rBmQ#<+mb-ugYcmh?&974<&hQqXC2m?0`n@P8G3FA;;%)dYXL+ryjUnbVs^4PjCebU53Olr>Mo=j9=s`AF;h@tgJz9)o<U`z`JHMc&bmHQBY!wTUJpm%ejkzi*la(&sjo!xcNiIZQ>?lXIvBgxzpdEdFREDmSZkhnokM}t`6Bai$w~Fe7mRoMwTcCNaS$7|8N`}FC=I5bXY<$o`Mc&{{XPo+Cp98;Pw}d|KdpTb;%SKL2bq`qciz<B>dYct_w@X$${6@v1=cToh&O`JJm~H}dG><&nB@MiUn!5mx2NuTdH+V2hVC!#Z;s}7v-~;p<{K{{-EfiT$h-QypJh<?+DRq5zwE_xFGBk^n*SlVJo#%sc@CL|9jPXVwQnQf^VENpNA#*&|298z|I8nB@89pUO$QPU2VQ@D48AbH_8*}Ps?8?Wf8ul**-HTlX$s-eD4aVw+JTn&T*rf4%Sqpl1MiM32<)m5y$tl~-}axb1+iJ5!t;`ayaC(}z1#62-*%zc=BN)l-XB{b><!WX1j^qWt1ss_`eOk}iQc3g_uoI+nWt~Zi#+|Ftxr?_#(Vjb^Zyru4NH;'), 'overworldpipeR': ((16, 16), 'c${UE>r0bi7{<RuK|w^IOHsG?wC&xT+uWv`hss!*oz>~o4jO%tD9EHhEw!}6W>)4Yg+62i5g9}W%0x^ws4(a+`t`hzWSSqYk3X*azOMV;JEl-F<yzIGDdiv0ao)BO7|5h*!bM`*PyK5@x0Y(@TR4M$B!?_rLvsfxd7@G@<y|Kqkr6Lue-_!7wvc~gH)r3J)9~En?s6Ri^DXGrZn6z0x+h3%LLoBgS*Lu$k4*~iYq+|0p<mt3<%Q#dchNO_kehR-$csC$83u|OplIAl_=&krUW&(kl8@ZWqd1kvmBkurr#0^Wtfl|!X*_XN`YYZbkx^q4ADt*5G^A5_CkKCD2It>ZQ1eV7y^`3(hexyxtfjK4LJEZUrG*AMmYOI@XL0dM8Fzlv(ET}qJ!T_QRdIL%gojna<DP#STixI2&7^(l6zz*iVksNv-iGP<dW7q<NsPEA@;5MiA)><yMHAkC61!Wx_jV5TFZYprS<b$PxwL&M<;KEc*`HEvu*c~{75NuG68(*NHYhagM(@d>c_z+<FDK>vtusLezbELKYeucorN3Dak$myES4#4u`4rsOW&hDZmD4i^C>_kE@rB92;xT$>n{ZSrGC%8nVx#W0+5hezeB_ez$A&bzezp?m+eycK1*zo|^vyM*RjJrCMev1$9;<7)hXilQ+TY6m__HX+wH@;QlG85I-)iakT#pjBlcCt9e^BJNk<XX=TmDs3LD_%Xr%FytY7Bm>r~9Me59W&g92lOk^#6Z;|BxZ`tDFqT`|teT%u(@YsiivMpA_>u<oqsQk;uzf>pnDQ5*l5-KYz+j=>r|*$~Jm`wNO1`C%v4Y^L-uKp*+!_j_wT;wel00TeAMnlEnwo4jNwV$I-r(o4;GBd+KC(rHRfDHRAtr$#RST^+ostw2t?}'), 'undergroundground': ((16, 16), 'c$__w-A|KO9LJL-UM#!OWo`^XC`e!JQ%Y$;pp*jT9R*ri`T{M&c#}bJEzqYeV1c0)6nQaj!Uzb;oYSBP%jPuM<t~=&FZ%4*i(Pzj^5mTF^Zow5=d|v>rtSHATnE45e|Ah@@0iY=6WR~|q~pmc?)~3!JUpak?EvfY4vvjy)Qj(ijTa2R`iHumw@9lmsNR0dz`MU0`|vL<+i%b%w<uZOr*`8P^2e93rJhiE|A5Ye4>UhMK_A~jHTjV8+XvJ=eoxuv5w$;^P`!0b`Q4}37WZhn_cM;g9lmZI#WI$nZ1zX0?>?t?`4u&(mq_7t)ID)DBP%rha7x+oYwR1R7$+Z5&_2bdrLCMPwDXlz$0xZKs-~C4-UDp6cF^|7oROM1r>^4jl51GQD`*Cj7zP)}tO}5!Z$fKxQ|R!buXJG)>u2f;&Km1DZ)xVN+KRTkjp7<FUuqnjGc=-X?8R_xfD7gpG7Sz&Tl=YW4r94GKw(1<Ip#(#>g{BxuaIM`MrZ4w#uuj6C-a56feb@)n)4!8nR9~T4l%cD468pvg*a#H3S+MCBTLtS%{fj<#|@0`o9NsT%7Zf~8-`HUkKpJ_VGk@}4=qyeOJH&dojZ!f6HjAu%3Sf>!s<?949%14o8^*!0Y&FLD)&4^T}g3nMj&JElF@r-(FgCKzP^ccW1pg-T}u5c#8=-@*gG$JTOmJm2ZjG03itQu{Yjw{KE7#+1lsO7H2tfTBwk{WkFX|BF!il6c>7nhfhbx2I2qnJ_Sqx6>wh8jE+Glu%f1L&fu=W!YIu!;@okK;Lrhb9!Y78t86mrEi0tkuE_BDJnty{iyvs$mjM_7W#v4Wz5dMQp<PASSF|tm!m?OuN5E<t%`4bfOM933wK@pHKj&BP6BcY!r-y0=gXmh(|uCD!oIr@~6n_D8=BH1mY=(?uSd!~_sLLZ8u2+Cx+z9X|^f?W3`O7TBsFplc_92N4e=qE+-=o&_mCA<Awbio9dLo;drOTie*kWBH=LYj}AXhm<TKm?^fOo1m%o|sh|N+R_OzL`Va8%tB>n@nfXcqheOMAPWSdog_M&Od?9H-@2e2%T$ObP`4CP9XKf{^vhn`4xu'), 'undergroundbrick': ((16, 16), 'c$_7Y`BM{F6ooqh6&z8kuqHr~PC}ZH5VCf+1RPcgD5Z|0<BZfe1+t_e3)vuGLf9c-QC9gEe{;$FaO%9<{oY;9xq*#3uB}5HIYIV_f$bx_8#R>V4C?z8BE@6+Dpw4Yzqh%sdV!~Sg;~9!(|k>MvyLx&C^$fs99}tVnHqLu7XKeB7{wC;#cM)^YqatS{>lkj=?bHCi9I=sO^u<rB6MlO-cb~v@Q_Z2Kf<G+PIqveuJA1Phf=}@9pNP1#!K#vjPo#P;{C9W`j<s#$RNCIF|?e;x3a_FY5~t$0d2KPcy*uXS_ym9!2RYUQL9FH>!8ir);___eH70qNo$W#wt;KA-bVk<1<t}1gTis?TNzCe{F2AFeTuVkL;r4zVD5~O+!2aq68&0}+Ix61M|iA5)cl2LaxL0i5!*RM38fgm>rehWC8w)+j{p5vdZ*sf9Wrsx|B2`IzqptF!T0uW`WHXoSoloe;uqA#PxQp5(Ioc%p5a+~8Q0QhI?Q<#V@fcI5}U!Ur@5z3qlBZ_L@QhDh13;<C%A9S(Gj1KyJ`78i7gP7{!eh1&+wGR_wp&e(m8=_9s9(bX!VJBseym{kkF?1YBi*H@p_}d=*AvOAc0@>ag=UwRL*gfFBvGd(6-O$99wG75tV#S>lk&jiOc$iD<k@5n*VDq{_6P_BgIQXcY9K}WH@($F8t73An<M-Gj~kbIug`L6l%nBy9Cy&=vjF`qN5C^WN&mj{f2ljE|A!-W78to{E7Biamh}p!@`3CP43^tQM!gAOzd4VxqnS}a-Njz<yieEiRMqt#w}+32YTZNFZOSlEuEn_BZS|r@jQRZXyL5wX-IqwR$AEOuSBEcwjR#iTb$JvZrPDL_Q>0K`9f+MIAx~0-FRj-`PDihS!iMGeWxq_lGw@t5$hCH=5=SAZ5@5$kCtx|-)V|oDSRI{P*+Q+nQwSE8$3v)c`R@|pAw|$H5Pax+V_mV;;Ft!kD2CCYL2JoB)yR_`t{#<oSf#D#GGKB{{SX=&OH'), 'underground?': ((16, 16), 'c${UE?N3u@7{<?ZTlNA-rVUbhPJ3EP!M@OF<K{Ne4xKs?q%&i4blPBn7U+A_Ar$&Tp<tOB7niwgF2Q7O>arCXE=2q=9o^JqiT}@U5675&*oP}m@|^Q~p8LM;>j~Uk;Z*q#LQ8+*|9KVvFZVfqV}(zz|IV>%i}=1@<fDZZI<MZw_w_Bhulzvt_9|`RNvc!_$-9rS4QF}fgFeiWJi5Rc)NmesFipe21cv?z^n;Tq18H`hxqx~+f#f{En|<eywkSjw*RX|h7<y0B5FDc^S;RGdiN?eXia6I07JMj;F*Ht7Xp)wJERJ9nx41{zVkA^v!xEjsJe;HX^Ag9dFXLY*6S#bXuGy>feESo<KQ7T2&mu>1LQ@z=rg0CZkqkCQ?yQMA$Fas|*pa!yps43y?h-Fs-{JLledv1n7=8GN*A8}Lie}M^|K#X-c8p9Rne4=tDj39B`u;I?X1`+e{!_e(Q6$-kCoxM)s=(RR3f1o&!V=5SkSHR@OB(-z(JuP`>zPl&BjZq>7Z3Cz*|)R7vj_L+Mbuc1%)KY*+78hi6SXJjky97&L<(#$If;}jn%C?6`f3)v*iS}i%ghkJ_n7p9e|Yt+!$^u<<K@(Ien#-Egzr??+Mh-aWzdJ8NeNESyYL%n!GAdYCHf9Ot;3V3qIW~`JW67oozWs2RkxO#=ls^840U1-^`SgRF5g5ldZ>1_Q{QodrdS>&Ijix;_&nQ(gnzPwq2-E}5A#R?IaZ({Cj5=h(fQpXspW?ZT)RchkrQHmf{zzbVsogG60L(-Bz=qE|Nb9eA1e~P`-rIrPl+x3%BJoB*3`7do1!JGBmeP<<tJ?1A3*tR6uqcjKK%s^@rzg^(@3t}NHz~Ic|XRIniKm4;g9I=le6p^E+Ey}IQdN(oBtf{(3F;YOR}WhVTlxJ7BhB>o|^*W$fw4{TM!u*drD7=z0sV=pOZ$fPv|JBw+qAmqv+d(+ScXMRQGl#@}4g0+YV!B??U!=V%*(<$@4y{dmlQJo6V|=O{$X`i;HTrlUlQjH_Q$;o3~M`*tBm|B5SoGFEu6y)$%r~bY?8hz5EL*0S-$'), 'undergroundused': ((16, 16), 'c$|IH+i%if7{_sfW|}!Pnado9(i61hFhCAL77j7aNZgV^T$~KrLWhYL29*IVgK?pM_|Nx!Yj-f)F1{B{`swpNX`4G4p>%eMv^mGFwLsFkKw@CCwEm2h>f5XWxu;~z5p5b+*UEU6siF4m4}7l=k^cG{Qh&h`ZX{Vt$O96Y;V-t~Q{EwKI(U*OV>??zsxyZ8c?_XzgYVhkbo-X~o)JA;Le<Ij@i{rm9R7Ho&CeM&q|StSYVYy_@!XJjYlXP6fTB<FSScWsYanqtM!Y+NV9XFTXW&S@dBM8&D>8otad^qjqLP^#Y8m0I>*b#7xd*)4lBJRT1B&alf8LuN9XJnoH_vk!*NeLAslD4TZ}q?TcE8WlcN#MnWRAnqPA6EG3kasFP<!Xh^L^)jZ#ak%NB5-BnK!*WAomXDS9zWmH5|5|XFb2h=MdbjK{KYzOV)MXTxw}TZwje9g-FiLcg_(z`9XZ1_y)@Q9KO^66m!YmEzA3kjoDSQK7l`f03TmLru`jj!5p^LDk@}Owet&_WkVjiDdeA_$@)(>V+5r)f^=kItJ=cemk}OqB@s^6A=g`w>c`;fpAc!#+7KEoR%q`dD^h8Kd((tidJmzv53#V1r=cXY(g$pcdAt;g*ojpTlq=YYm+>N=W<BE-R)Ev+oD>MFtc{3@O*N0w+avr1CqLI_'), 'undergroundstep': ((16, 16), 'c${^U>rawV9LLwx%@w2~qFf#xcmVMcL@-^OYpWNn%X(2ONxXzNlsj1pa!Hg3>rGq#MsIpyc>z-(K~iT{b91Zpw|qMs(%PyQpPh5I=kt4hzw`SYqk9f>=@NqJUBovJ5#KsMB>j=FgJ7nJnT;Z*-&ZJ~BbfsFU%WzXYZpv|Q%LT7hQv07)c!Yw*LEq9^d2Qh;y&Ie;o)YHtVP7u@`$}&MirxlNM(S@I)-SrgeSRA5Dj^eD1Aq~aExf~h!V~oQ$qPKB*!8|S8kzNsY8R5g;=UX`#n3!X&a%;9uoUM&@>W)*dBz^xmdxGsxUbZrr(1aeK!PhH6$%k;%lJ0ZzuI_V<uBVv~Yyx(FpZa?&L30rx<(-sL}PHj^iOyvS^ZVF!YULdOb_;D7^FaAATi<+Oq`SpP;^wGoXc4Q@^9n4&Q1Pf%R?7emF$qa0s%Ad9bbob=96{)TO>J`P)}&AZ6QN85oCuEr;oJ0khi&|MfZV^NO#%Nc;}!%T?{@8kmGXou_^{e*no)2+a6A)RT)9Tq)|Zfh2f$7}Yuxgc|-Y{}GvqNRIe}VK8G0P&pD5nd>R!{v|Mh6pYR&s<r0R{1s{gx`&+bliGbNBnL7Z^)@dQjybU8TZ%hIm<Kl*hj}83GpbIA^j(lBNd3xoSZogJd*5v#@Maa<9Xm`zZdgYAFcU0eK0*MN2Qx6+JP>tXMnfx!A=7~2Oz0VQA-Ix7Y<Uy1-fK9|v{D3&jv`dHQUnS;sw7HWCHLKV(+aW12(gMM{ToI6?G}u;2XR)yp;4|Sa3sE(%vYtyWy<?90x^qvC67xt?n1!wXt#~So_vW~8ToG`nQ2m2nG^3%zlqS;!lJI3K?CW%>ADqq>nOy0H+f4uq#DDiU(VrVPtQz+It7b!3JC;U8-#7WxL|eSC-!CjEC'), 'undergroundpipeL': ((16, 16), 'c$|fjSx-|@6or3-LWgUqhENNXFoh}jU<ePOe*g&`Zp&?p2?7P5P%(iB9S{v6h(U<RkQk)&_O`b;(h*uff75cGb7>?#=)-<FIp1D;uf2qtdgxm3VsPyvM&t}!(F|-eD=<C^qH^>FhU6^lhxD%Gd3A-iQT_NO2KK+f_vI%HmIhR|_F!ObAAUIpM>L1JnN{e=!o)8SpNBnmOl+3wg!5J7LC$-RE+AMNp>OMj>%D@9i4%x&0gZF(FikDN5LkqiI)_Is@EVF{(Y?5fo0DM-9{j+tdIocS8w~Az5VunBCyH>&r)ZelfIz%1u=G#f|MeH=h0c3$Y|6x+5MO|8_AQK45mW{uq)~*J$Z?+eaA#=`rm+P)`1GCcZ?0`cRo8upn{htBGoFKO?#(41y5vbec?yTD>6_`D>9hT-tSvB+zH>vyNW8%R)X%Qc?qO6+1Ub)qXFbaL%s-~j_SaS0P|?_f!SyJHqiHx}S=2pWfsX!MAD@SGRN_6$_v;Alz&sIwBbJ9JagJ-Z>gayG5O-8a)L*0<TBcv|+v~@IaHq8S%k?*Jv^GQ6(FbYw2;PG<#KSDC)30F|orhsO1W_$<T{Z*r@G9?AiV$jBVCd|JckeTNls$JWhuSC0Jbwat;8rh4_Y`&|2QigJd-wxPbQhK@SE2;rb~B6}8qelu`&*wb^V$FK1vnFwW99gg5Aj^PsISq|#QpbdtMDnB|CVRV+&>-Vgn29`GZ;?g`OIBmEkEqeY&UlQ8}0q@Y$Y{)dN1?rhEnp3e4@RSG|%=`-jmdLp{);Y%KuefKM~^fKi*W+#PuET;_%UYLzDrQA0ZIr9{7?)NJ<8hN`4>a(H+@A^<)U{c%JX}8y@U%<N'), 'undergroundpipeR': ((16, 16), 'c$|fkSx*yD0EKxl(YPdrmYEK;rIZ#*r3(~6W0XaCLPCguEQMMNW$6MH42x`q?nSYI8jvO?>Vpf?(&8g77>xhwc;|MCiNyGDGV}7yx#!$7tRo1{wFcH55fnl(dCDIyqu9Cx8Ij4m4Y|jUq5WU5?4%$uG=P;?Kw72;Gv-5~I|^=G&_ozgXNYpDp;bs9ETUpA2Ki(Fmc1Y7ioeHY&2=y`4P+`EIO4~-vcBwifQlPk!P%BkGzZ_{T<ZuLV(*}wiNcyXKE;bhRv>YP!MJz@sU#y_6j|nRV__Q?+Qulantujs`X{=#lgQWI1Y1%Gg{BIu!+(nB{l(pnp&1L{Qo9p1z8xrLBCw>6(3jW;Q`LyVQazMf6XA)UGb-?c>?<^Xg(D2pbR1_o9F(_a2)~n|e39A!)s-6Ro$WuT2#Uy=So1XMX5+ZFu!Zxz9+WS|VEcRwbK(FJQ`3ommj82iyh=O~>R&yzj`ny87tNE<`r_zMenn3rgM#Wta7qJ8G=jgt<@)D&rgw(+m*Wj<2@IsaqbreyxTXpDaxLW<($U|%^3fU!2cAGj_RzMOr1{Hzo9Ih_L+8tV%Cn_>{#u9~0lFDpIbK2DdH&XN0v%f!>R-AX!@$AO2`^C@p{}eWyzdk*vdu#==*89P4V07bOI<#ipPqj!DdgAD{`vdQou6_0sbuaT>3<dm&r{qEzD8c_Ak>S`Vcz?KdoMmA-&p@&p7&P|ucBrB1M-^9C?osp-#tX<#x59rJs5@dpFE#mbbpHO?@oyP13eRzw`Y#g8hr~1*^gMR5%v?z@+5bT=Z3xD`sbjsdtoFSD6q{zzew_bJjC75E3mpo>R+a>#cx@v3Bd'), 'castleground': ((16, 16), 'c$|HcdvDTE7{<SX+uT4Ll+v;wgKec7Zbaz?+A^WwBv5XyBg!P2s3REhf;#=+kLSEx!kqfYFQ+|ypZDHY`vPXMgrfa~Q6dVKLu8M0h(twvyZ*s!iVPb@VRk;&HOM=0bUQw*q65b{U1D1^KdO3!m?&d9okG(z6q%0&x~@Zt%V>9*-m>Oehp=s%P*oMNSnQvAS(ef2bZ*>pxWA%fV^2At7}vjkLN|?h4Kp6*POy_m%=P9iAKd0Jo5gk{j63UV*bHnTa4&cR?z`UbNYC?GC2!~m3lTg>?PBuz6TYw-2CpvhZgd5|--p+3A+?uA?d%z|&;M1w6%61&&7lAC1)41n4X=sn(;9l`&v90-V>g{bUN<S%M_QgV1>2&N&xXgj91hWFG?qOx3}abig4Mqr5vaEH&AU*K4v{@MroKg`7~WpJ$MDT-nhEuEr9XT=d^QtS*VpUsR2%oPwy{C}Dzz$n-^XAuxYgT5F3DsPy2W<M)M;Ml7e2-0z5OuxNO_y4NwNQg*P$rNQqSLco^{rjP$-1)cnr_;=>C6tjrY#b<~umsKT#Ah8ja9wHpy<WkE`(eOeO=<X8#Jyy;LfpTrLxmBvJfcuSfawZyf%-AeYNwKcm2@xHxqyC|6xnt5qTx3}VRU*6nub-F01}QmN3HN~I8w$7xRYqfthL_H=<LOSB_AW;h&%AP6*TF)9&)D6zdvBfYQSH`Ip2HU'), 'castlebrick': ((16, 16), 'c$|IHYfsZq7zgl=U=*R3wVR7*2wq_65I447PtR$`7NapSya4AcW0w{}Ocv&s|9j4}v_gWu_~qRCZ`$W+$CD`rB0(HS2)Wo`98oO5xZD@1bc!$<$Z>=qOmN)s@b17N=NA*1jlnqs6Pz+CtME7>lxK;|@=ELQ2<`SqT#Pfy3lSqu1X1@;%Dj-zz#@(?WR+ISk@*iW>rL3U4Xa+0Y+_h7)L%59X&Rl`b_1qiLD$WDbdt?-OlLDp=hMw7E%GIHU%!ImILPxHMNwd}SYSS%SF$X_OkSI$Bcy4H<WwLTq(r0%>_#0y5MaGtV>B9(;c!?{YnAJ{Azar*&+ADp@xuVk-IrjDVYOPx_ZNh7UQugx?)nVA?@KP+z$c;HZ#0`!r@On~R68YRqEgoOfB7UC;P&>{-#$K)*G&sGLx*YVG*@<X15chl!}F~j)J&Uduc&!R^+1iw;u?9eAZo5;(<|8rxtGiJvY=5ZiW`z&-{8~dFWB3Ei^<ictX~)1Ucb^g>EWdB!E*z+eV@j@C+B`xagN$J?so9?>>I+^dvK<%^~30&`F;>$@6Epa{ts~eeN44eJuCm4QdukdcIBD6XPJNBI;3a#@$-`YoruQ|vXA9U_w!c00n0KaYcrQr{mZ#gv#Y*nhDo-zHEe5}e*FO!G``a'), 'castle?': ((16, 16), 'c${UD=}#I_6vh96rqLq8u%m!}&{$<tRMr^~P^=M@#bKC*VQ@)p8}}mGq)XC2`t-evX=40v@@6LUd-vRP?~h-<(YG}8j1!#5P3VRKrPqO~%1|_g)YE&Ab|kFD;+S>KVO9uX#t}q1SH<_|G0dR>Mem?<a!ee*V{(rSb70UZNd+X<Q*a8e`O(t|r)MVGojNSbAn96{q-i}EeT_~@l3w@#?97AB>BnYn2lt~poSpZX_an&N78*wf(0U3<RaNM^4r_3VYGofE*Ano|g-J6mKeqB^T;1Q2SKd4Kf81;^Rwbz_>qA$WCksWXf~DnEVqNoL2!RlCr5du5h*CvFp_oHXOfzLsEQ-`G_sk`V>|HFuALO+c7{36)A0fU{+k;dtU@Mctc6O6#8~H*OxqJrMY#N!&Hqz-dd(Ok<3B2JSpP%sO?@yM)4QdBfl*&bn$0LlN9#|f1CY=@x!(jdI!Q-8WJFo~LxCo~&%)Ia8+x1tPH_yG^_(cD!ij0f10ex?_>S(u{*sa#!^@ZN>xA!-czuY}WS7}pC%QVn#*3mcB7wJ@=^W3+S-Qn;=kP&PD`Nq*c)#LN#yvFvZt2Ci%+?$C~sSLpteBmQ-ctece#lzzRK3@)L{)(c|%(#D5>5wPR^ZhAGJ8-&uu)71WxhMOR%9e0_cg^N6llZ>ye<!^BiqGdo*zCfDXLGO#UgEEAuZXpV8cfr~a5%(pU@=}{z4V}{Ey|D2-#+W2z5C$yW7^@tMy7~^!$ZoLXV+=VtZxIC7hllVSSF1_wmW%5qfy3}8Sf!>ip%LklJP66NhA}SNW|9>izS%W5nYKRzLvx?+t-!lI3nRC#G)xoO*_f=JJ!eh83Bon9R30EUfUJ'), 'castleused': ((16, 16), 'c${UD=}#I_6vh96rqLq8u%m!}&{$<tRMr^~P^=M@#bKC*VQ@)p8}}mGq)XC2`t-evX=40v@@6LUd-vRP?~h-<(YG}8j1!#5P3VRKrPqO~%1|_g)YE&Ab|kFD;+S>KVO9uX#t}q1SH<_|G0dR>Mem?<a!ee*V{(rSb70UZNd+X<Q*a8e`O(t|r)MVGojNSbAn96{q-i}EeT_~@l3w@#?97AB>BnYn2lt~poSpZX_an&N78*wf(0U3<RaNM^4r_3VYGofE*Ano|g-J6mKeqB^T;1Q2SKd4Kf81;^Rwbz_>qA$WCksWXf~DnEVqNoL2!RlCr5du5h*CvFp_oHXOfzLsEQ-`G_sk`V>|HFuALO+c7{36)A0fU{+k;dtU@Mctc6O6#8~H*OxqJrMY#N!&Hqz-dd(Ok<3B2JSpP%sO?@yM)4QdBfl*&bn$0LlN9#|f1CY=@x!(jdI!Q-8WJFo~LxCo~&%)Ia8+x1tPH_yG^_(cD!ij0f10ex?_>S(u{*sa#!^@ZN>xA!-czuY}WS7}pC%QVn#*3mcB7wJ@=^W3+S-Qn;=kP&PD`Nq*c)#LN#yvFvZt2Ci%+?$C~sSLpteBmQ-ctece#lzzRK3@)L{)(c|%(#D5>5wPR^ZhAGJ8-&uu)71WxhMOR%9e0_cg^N6llZ>ye<!^BiqGdo*zCfDXLGO#UgEEAuZXpV8cfr~a5%(pU@=}{z4V}{Ey|D2-#+W2z5C$yW7^@tMy7~^!$ZoLXV+=VtZxIC7hllVSSF1_wmW%5qfy3}8Sf!>ip%LklJP66NhA}SNW|9>izS%W5nYKRzLvx?+t-!lI3nRC#G)xoO*_f=JJ!eh83Bon9R30EUfUJ'), 'castlestep': ((16, 16), 'c$}q^%Wm306o#Lmn@9y>d^fS&h$Ov4y+sKD?AQ(%(x^?EUFk(_H&q@0Tw`pE3-p!$&KxPDB6U%<i%&C)`F@`{b6l*}xVm|RX%-8zMT#^}kjy5;`1_cMCy8MH;UVsAZJ}JQaeMm>$#jhQJVP9hk!2~S>4f;*FUt~1lETm}=w<_z+BRl+fz|2<`uzZla!&iA$dS*dA|st8#Aq}^qtSpQNt98kRgo7ZonJ0X_`V0%?ZET8=yXrfY8|6>dW4hq3Gw3SB@|7CW*AU)1NW<y4Zqh55QJxlq8{yej_0-E`Yz#z0c2Hyq{zZAm|rsg=W2<;pif>HhLpqW@dK6-ctpo_nWs?=fAWVHk?_NFpE82b{X2hM;^NhSe990$BM1o3^{H=~X3$!#RyX|1%c1b^GAQRCeUZcO!+R2(v-h)MSv#<82a2Nnx1Y`C$Y*Tc;t8&<UsDgFDB7Su91!iUi>~Lx*=^!MbC2dAn=i1)Gkp3mg5%gQO&zi<Z^GW3vv=?a?pc85{(<lp<r-f<e}Sgdp{i`QG)=4=gPqYWlQ3A_oU6AtIDGmXw&P$Nr>NKKund#>s;WA{_ji5f{|bk@nqjf`*YWQCN18)P=Jl$m)g(yUs-P~hZ|gfm!*T?+y$jQ@@#OI{9Jku|1(mhh-v'), 'castlepipeL': ((16, 16), 'c$__xTT|Ll6ovmlpW50Ht@VbW)_@AAqca6<813LC1OkCv37}!>DB}IDt#(u{qT);YV^>c$oj!bXvQPFtXYZAjv+GL~Z40@ghFngAmDm51FBq^a6NRFMHDLwwd<31Y0d#h{@xkSW+dGNtn=9BQ3rT4enx1ag<xIjd4dnBA*tQKZo<x*iL{I+^J`Q*ZFBgQEmar6yBA#4>C<zP^iA0<bMYb0gAqWCiR|N!vGgQ|#*v1!}!{yBnR2%oW`gsl^v4U0B=ks$D^?DV}ry2}XgJBr#3=teRfo^uctACi_0<$<eIb`$cG{d@WBAb<wGc>FhSX?kk6Gh1&7K`EYs2{Fg4?6pXiLr?}oL-z_yIg{*rJ$-=mTypf8wEK_Aq{z+hkI}s9o>C+*F8Wu^Y0(+Go3ZM-^nYLN+@mEFjNgXJI}~vsHaFILiO*vdhxcqjc05E{)uT!Pt9Q}G($KV1^gk5a{+K8e)zc%JVRp`_fMhs(-7Xddhn*hMeB$!ghr!=)@ze^Y*vZqW&=ChTi_QWEUu$gdtiFjS#AS&5BGR#z2LrD#h8!7_stDtGXkNi38;#Mw48vPNn&<x3OjpSI5<9lW~z|VNl2+UQfZNLf}wHdjddv5B;nMmN*a=sfNrR)eg-?cWzsm$JeX0_kQEuKuF!KJ=*MzQKsX#G9E~E81@QAc7NbiDj0cbqB}Ai9=AUKu4Z>Jl`iiA*Jmwd|;Cv&b_x-~yoAC~}zpin9eu~5WJ^Fr;FJaWG4f4<4eucfiM4frfp;9ShGT_7U@gYn@W?s=@XlX_U_PPZ*#e5uJ!S6pU@`l3tb-Yw4{__-zM@NToamHq|*gs>bDCRYWft~UuOg&4qUK>mcnUN)&T4%NG0z6(fR2El`$~d{$r94N+y~-A{vZHAVt(V8PrU{XHim%0JUsqG`dV28}QeFSF'), 'castlepipeR': ((16, 16), 'c$__xZC4sc9K}CGGy#PwM!>XH)27L(qR=W*5P2{NEW5z63nDQ-22(?bgdi4)8e>gj`>Oq>zs^oheR0p77jx%7bMKuYr<Z|yE(Yx*%=v%e^UW9b4|XUT8fLjjb;G1wHqZ@&+Vf4y>lIA1M6FgO9*;9TI>FtcF>J#w7J?zE->q*;{qwC2in@xDTO*lDkS}WJrp|h`OsSYBkyvHSJB7pbfRV8Y#ywsVt4Xmp#!7OTSUkeYN|>ilV}v6iQmIumEk`sOCKOyG5{WYEnU;5Oy1dwi92k`{*Ed&u`TLs7k7pdb++$(Uk74LE-!wQnYO=q(!|wJoqRTNx+*8;`CUA_pu@5`t`?{wc>c8)adm2<LCAK!J7<xe>ujV9cYKC+=D`yXi_uqB6usNJ;Y;AJVZPPn$qZe|wDCX5$n1-ca6Z*86?P0*~5+06n=bnvft;SKa!LwTBR%>}>!7K^yL>3lXXN1FHhQ7JafXylMyEAC#(c>pfemlv8$HT*^X}R`}yK#@*m+T$)%C+0=W^(!m-W_-7cDuCOEjq_7dZ)*{>m2d6-Qe}B7X%mQ`1hZ`_;h_Kar60#4;OuUy%QSEH=LiJQduv_oby^*+)KkK<s=6e{P^c*cy(CkWqntAX6V{2LZJ|6XFb^yy`)h#ixTT)UGi^>0e+pIrPFG%S=*4lTl*}nmCMr75~?^e8d)NjO%W4a`5(#nGQnVgS>F@cpF}cBJh3c!B^HtzpU)@fziqvi@A~uOxx^=dtIIQHW*_7C&wlNJ_y-ps`V!rf7WMsYve_)B{Xb|n4yjeGyfjLA(Q!>h%cObqaGF41p8k1X{DBNwPN7`UMV6|Bq9|g1pMw{Bs7gk5!_pe+SDyUt0lv8z-e0^YtE6QItQl4(ERPC>g6N6K&UTfOu8>}f%M7e;<&;%^`tf@L{+~sk4y9+sydrg0cZ&H8sZ5Ih07Q@mfB'), 'waterground': ((16, 16), 'c$_7Z+f!Os6o>z{UZ&}TGfiXdWt{0~9-8Sxrk!cu+LzAsGPQ|=fMRV!)JYT5)V9VURH+hf3UU!dI2`bR!cnvVR3HKZ=Iat4*6i7r_4}>8_O}z88?;Z4Xq0rCm8)o#bvl&-?Q)*RQI@kqja+PvW>KTMr_egkIEV!K^7iMH3o7Mogfl(P*?x?s9^*6<=tX(U&B}daFWPz8*TOQ!XzhgAUi_2W!?&mxGSt%%YRPq4NiS{1LnGy*t_EOdn-`8H{F9Ts$|N{Zf;6&G+_Pr1f0nrU;SiN<Qr5P}`)m|F3p5ihT8d9JuJU!~626&xaJbt$cfPm9^1V?$ee)WF*9WQQl0D5z)I}w*%*&XQM%+t1>>}@chIek7PAN~bpwP`Lawn;AcZ*I+WoTfCqf~_Bq@Pk~m6Fd+E&MM>&z}<iW17JHENTA|^|B@!SN^>|WFnLU8w?M8OmW*!E#;>X^%1d}NI$mX{`n5woSZG~AWf%L*`=y)Q{RizJy4}q4|#`!TOSOgtSnG)Ez%8n*tCqXX8H+^b5P3C-b>KdQ&hDmt$c!uU74q2oCG~6wnaYq=q8Q_Q|KN$M=LhM79;Bu2IN8M6cU_g<Gd=Q=xA|X_?@T=zZ1GYMPO>2)coIk)<29CMyn9#T#cYFKgD4hL9ssp;i4n{)npKx`7ZXcJF+*5%VMJBUM1^XrT_Iln&Q<wRH(~+&oWVp{#Be)M!H)eir!Vc7BkPrN8!I+@yYNqpW;9?50f!&yz?HXhbk8pjkfgVvR?Ewn~$c6&sgzVEwmG1F7{PUccS7UJV|aj86xX)(*JfpmHm|XtJJc>?vAjTiBS?}g2pk*8*b54IT5}qxd^A}pfD(03mXr={)YG8xX#Ibvd4d2yUM@p@5V0{JR?8S5zq3rua|qNQA-D?D(ljJ7l}tt7<jFZ<Md`vvo0KTg{AYTAMNo2e*5YRPNH7<7xI@<8`P8#)y*|7)EM!HGq}wY+_?4@2SGpa`8k|s1A)m2yha1hO$OZZMj878E5D8t{cDbeyFajO7{NaB9k%bk#bcdiu<u>|2i!PU*Z'), 'waterbrick': ((16, 16), 'c$_7Z`%jZ+6vzLM87X%NGfO5j&W(FZY2V&UR~3mt6k#ATE~|h*-xm6|wp4|YalcHUExphJh3Jwo;wH`|%a(2b&u7nGe)#6eb8?b%zUO?7HM~ikyhWXN2krD8_3|#JV45P^DBouPMT+cG8{VTau#av!r%LP3qMb}pYM#KU>>~LOgpRN&uQB>^B9^D9Wt5TF-?T6MjP6+ueISov=0ufIIl<!3Q)-+Lbv#tGhA1}qD7X75vw5ks%Y1AJQE3fP)f%Dd<{Z`Sixe7X)PIFFK!w>)l_|(AB}0`%q594XTIDoOc@L*QiS%R}?a(@ngKL<^<6Lq0sqb9i?sT5E>3!VO8NO1EaL=SDbI8;Vtl)@dk%U)iE`x41MN?=Gt&*Tw5jplrtYf>3#{R-Jo58(wgmFHj)~j;*X&zX^9!S#Sdxbun<O^R6-AtN>sTkUc1Vt7Z!;?5&OYdnC{pq5I)P-|=*|Q)#`>5+$K|dsN2e)Y$*`dJ`qkec>Rn5Sb>Q~#lNvrperqKjV<9l3xw1%d2m?G;0l{P=c(#2aYYLywpZ1v+}Rz5Vwr&PPc6lgts)Hp)1O{T=|qr@`BNcJt=sdEMn{-iJYf%{u$w9n_!==+(<{=;DW1AU3#_&Rn@cl?~LonL5MevSL(0hjH=m?N9ihho&s#AyztRc}T)CHi>E<BfA}Mf2!`Ng9KR3kBjTV=Z!mLdzJgNEY*K9_g9jBKQVt_!N8aCrZp?3~v8{IgrB;%3Uz@zk>T1<P0`Bt9mQ9c*JfL3akp3ECDq32pU^R>|4a7NeV1pE{VJXvrlELP?EW<_fo9)QL2-<8$RSl$0CNo1ih=jb8qoi?ybJ1Z~Z-;i)VB#zvFiF4HZrw($Fh9B0tjc{8ZIV!LcKn;nR-i7{_*S%^hKirUXAJtn)dHf+ce}E$%5vfx|=Fi#!k3&Tz~hWBu-!1~ChlVCCxld78(QxE4+YJ4cw8PHCAtre*dJQ$+kjS<0MK+=-mfz4{I*bU>q$rq-LF=9@V_X`iL;(GP-$4X*WX@Y&-vZuGBnt!J6fdsevq@O$;P8hTgJ2@h8vE^wvuC6%`${0Gq+S9t'), 'water?': ((16, 16), 'c$|IESx8g?6vpwl9(oDe)O5ym#wE=dx7l(lQYb4+th7vV<~nMbK?{U6T7g3lP8Q|VZ0_SSSw<8_4h2@EmIYBg6jTuOP}EyW@b7vjH7R=dakz*3oqNs=3Xdf?%r7K7{<l~{BjOf{j9Kt3Q>;d%&0<Bkg1|5ZL2`vSL+Kas|NN@R`TR<Gw3v<hEAJOC)tUKnWrCEOC5ui(rO6>^m6!`vN<!qZlG$74?}|khnIQE-BUVe~QHdn0b664_#d0xo+1X1&Qwz&Nl&q8~#TqTu83E#Mi<SoSWf~5hIK$#VIf3#R5|Z@<gvI0aJ>|ye8?FxCXY#{$5_KC0RwS`hyk)suiDF$YuYbV6^S8VbXLuh?5)c$cVoElj#lF=$&W_`Q2+g<Yp7@NV%S-W5Gnpj@D$Ewfzro(thitMwprB<0$Ji&D>^Ip}(}3AAO3}&d6gJ+Y^xR{%H4ahV_ZZ>A5DnfjYVE^h*R@k@9Vb_Or?_>JGTSpOx88H`Qa_m{C$`aP+Q+BZW*%nau{+dtyvJyJMOsx4Yb)B=Z-0l)H$~am5!N5}klW;=%=v;f<yN-W53ymtol|{JaE<+>{QMI(n|-Kj22dHhrMk6#nEV<iSMPkJcVZg-5fA#~*O28ml2_YLN~r^l;6`h5Q0II}VS|s7riZA7PLfLPB$srOx~GG@x&gAQ+i1S~l`Zu*i7Plwrr<zlY$v(=3Rwqw&{lS!Hgurc=RjN4jmFePYK4c4YA@*qxAdJf!9`kyi}(Ty8A2;M!729JMV)BGooA&PyZkD<NjLS(QCE3bC-zczU;LeS|B>~eGx+mrLziSe-z!m9_08pH_SXwN|D-c`7SJ1eMg3CEFnLfFS;?%lp|5n!(VFII1or|n|7KQ3wF}iw3%>x8z$2#'), 'waterused': ((16, 16), 'c$}4z%TE(g6o>yl7sf<`CMrG=1b3hamcCz51&xpB(uGkG5Nbn9TiVnHV-PKEH3Slss!$&76xx}#LtFX0ok<{WOk8}K$35S<=l*g_l7y1W@LMfVS9diUd-4HwwM4zD&``^us?>IiAmv$(&(n4FI{TGfq)d|ErC-$KbyQ`YJ!P9(IZs2$vtKP}HB^OH6FtgBvJ3Ng??2&6>lNxHu_ot`zo)bwG<HOpaAfhnBI>IZ9knXz#BAB0jJcgmx<}}_)FpZ=qE4ccT|wRcioCweUhW&U?N!*>fZa`<(l+U!pQjcxzQG~<cOG)BwN2l@DAwgHN+!)_D$Z6as!>S950F2<Cld_v%4EZDcjI-9(0=;Dp|9wEE*Yb+IE$1FQA)=(im4dorFX1{19;6ALQXf+gZJn>dzo5sN6fb&&bvlgWROd|rMwtJNk);=u>+LPZ^?$Hn06S6xE%Q1_qcYh<G`o%Z@<af%mhB$03nBsY1du4THF82-w1m(KVUK8a}3jYx=r`B^KVl5{sk#9M_FW8PDTDgNzU>!FwSdZFJ40*la?XcPafvCFBgzAOKc_QkW<aP!>CD}>S9Ra$MhJZecep<^)hAk&~fVGp)c;7vigPGV$;`Ws3&3?wNFv@79yJeqQ9Go{$3_+9@<*YYxCEoH8KAd&z%Fj@z|Mh+X=WV1Vz?OW^4um)?4HweppE}+S|jkKFi_$g$=@whVk3X1WZPvCM#i+@Wp$RnSlZP1_M*KZiv0F!^aPd8f{!UafU`-BKY`$$W+`5lTOfR7LIrtOd1ihRioL{ce9^a&mhZQA7_ppBl^bAv)jXrJ6%jTbY9z>jG66>TOAtB?<N!WJB*6lUOGLj#uFSr(!w9l>qht'), 'waterstep': ((16, 16), 'c$}4z%TE(g6o>yl7sf<`CMrG=1b3hamcCz51&xpB(uGkG5Nbn9TiVnHV-PKEH3Slss!$&76xx}#LtFX0ok<{WOk8}K$35S<=l*g_l7y1W@LMfVS9diUd-4HwwM4zD&``^us?>IiAmv$(&(n4FI{TGfq)d|ErC-$KbyQ`YJ!P9(IZs2$vtKP}HB^OH6FtgBvJ3Ng??2&6>lNxHu_ot`zo)bwG<HOpaAfhnBI>IZ9knXz#BAB0jJcgmx<}}_)FpZ=qE4ccT|wRcioCweUhW&U?N!*>fZa`<(l+U!pQjcxzQG~<cOG)BwN2l@DAwgHN+!)_D$Z6as!>S950F2<Cld_v%4EZDcjI-9(0=;Dp|9wEE*Yb+IE$1FQA)=(im4dorFX1{19;6ALQXf+gZJn>dzo5sN6fb&&bvlgWROd|rMwtJNk);=u>+LPZ^?$Hn06S6xE%Q1_qcYh<G`o%Z@<af%mhB$03nBsY1du4THF82-w1m(KVUK8a}3jYx=r`B^KVl5{sk#9M_FW8PDTDgNzU>!FwSdZFJ40*la?XcPafvCFBgzAOKc_QkW<aP!>CD}>S9Ra$MhJZecep<^)hAk&~fVGp)c;7vigPGV$;`Ws3&3?wNFv@79yJeqQ9Go{$3_+9@<*YYxCEoH8KAd&z%Fj@z|Mh+X=WV1Vz?OW^4um)?4HweppE}+S|jkKFi_$g$=@whVk3X1WZPvCM#i+@Wp$RnSlZP1_M*KZiv0F!^aPd8f{!UafU`-BKY`$$W+`5lTOfR7LIrtOd1ihRioL{ce9^a&mhZQA7_ppBl^bAv)jXrJ6%jTbY9z>jG66>TOAtB?<N!WJB*6lUOGLj#uFSr(!w9l>qht'), 'waterpipeL': ((16, 16), 'c$_7Z>rc~X6vzJ$RG?fV6Wv~zjEI@go6!3OB~DF@#+V5!P->y2r7i8R7YYv9R2*)VKyS8CpukWQTmoTUx%pz*Kl9nc&ljIO$@4uq-}9XF99^=ACR)IlEMth5u*B9lXHRg(5~e@<8EvwJZfXs~qjika8(1cmF~<d?%QRaf)S4pHboi;Vcu|-GR2u`F)cH`DLR4toG}*^!u*5lMo1{TM!s#oLtW_FDIeUGQHqRWV?SA?*yJ*8{l;I4W<BRAgN@!wPRMI>@c;>0I1^F@Z661K0w$K6{iJ}}=E4-?;Bb-tX(_jcus}E3P6sJX^s#DaX^>a$)72aWiM6+!|#DuBTkBOKVIw_4Ik(bfMGU&q#)OU-V<_G-r>~Hi^9&=(z#uzPPn^;8`%A)L>rJ*}Sy)7wwDQsUo6{3cwD@mGcQL2Uiu}6j4Cu#}F)EOjdbU{wE4^yS_q7N+6Xb&-z`N+**SLvEAVVy2xoGQz`SBBD}M=7eV`ndjhlN--BxjM7P<@nb=wf4TC(I#Q?=DFm`a$z7#t1~Cl;+*Gv-xI#S{g7|$K`uK}TpSR0J#(^tz9&U*@gu#Ne{f{B87dv&NWbUottcmrgGAQ<#Z&r#v+zM^dw5p9Fi_az=F``7jW1DYa*2Mt#g^R0n%u&Y*rGG`ipK5)3Zs~5dJju-LykGtx_^03XY?(q&|kE>3-YY)PH$0f8pWGEWGH=zyKuxvVISY(0q)`_9DnZ6GrP;TH^wn|at!AV87>^)TKI%}VIPaXfI|C#f#<t)#W%(OeS>anosK{mYvMJQP#LrEYcNSzy=m-;HLT+sGNx#m!Q4JW`7eS)MwkBMzR2_4wJ|Xp2may#_vhZ>%pc**e8!bO;P%W8x1MZsXL^T<_C7RXXH=18)R7{pk(a1^IhwCYoKQLFP3>|aFwezMjy9=)GPX!tpoluSEWf`-@1y13V-y+>YR4?f{%5FNf1n!p9liSnm-=RC`S~~0&RNb_{j}bDgwmCgQ4glj4bP$S7pb$xxikBYuBTgQCRb4>SI|tXp^C529xPxMJ6&T5((ana@NkpPsbe-|{s-}#VXy'), 'waterpipeR': ((16, 16), 'c$`&}`%jZs9LE2OCCjEr5vZ52xWt$lW*D8ly=`Ax3RpH4mW(V2mH>rvDTUtXmAewA!nm&OE0r=VP?U`rQ)d`v>JN<n=Cfm$EZGmAob&xYIp;h%=Q%yfTQrdkbct+{uf`N~{tfhA1+~SCN<V-r^&VX$L#;oB6yGY+Jog;!ohT)@e5mSUoHK^0vV^FVJ*XRll-q-p$|I;7#`r|v&t-drN^6Kq<{&DAmolq|>kbdKAq8n_2kq!4>f58VF8xN`{cWr>+enE_5ku@Tx=<ROdx>((0N*`2L?6%Mh@_~HBcd0g#5jt|9O7cb1Q%^_F4+@QHBJ?|Am(LqNcag*V)k>nX_6A*^K+Y<rn!BL(G2=v8m&KxCANuu;wg<2InFhXQg+)%+fo5(B8xn`UBoi8g*K=l_dVpS-or;<4^e6iP$~V3${^O6#5wheA{F*1<xS&MIi`h=FlTIGuC~l`t!@Zyc!QgxDXLu$D7Ct2oj<@bl|`D)Vwik_CYmZ@p4_CmYfktX=Eu})Oroyy|HPHH1+Lv$;Irmw&YJ_&^d`k#>r{8IalLbeFFF^w+WwF$t+S|YK|a>>QsY_?+B`SD58&TDr6YBWGj)V3eN4M@MCapU?yeM2+4{xX4&mK7p?&owZEG*Mn<~(i{)3j~mwXdbaQ^ZhjW353J-`rtChlbqQ~Wumu{>wAUewkY-_E@f_3r;Lgg3Ey78uC>P20i|%@YTluk+EI*r!)`aV86lWZ%)ZTEMmPik6uJ<Pn9llAF$j0zGSQ>7L1BAKym~=8?TwE|`X?A9;c;md6~;V;w(43JX1cfE3E19Z;ya<>!Zczhm}gu=hS<BzHnr>J7ucp5om)p*!^_uFMI}^gAjYfnp|oPfr=lyurKq7vY^#`qQuJSuWs=D|D<Mp&8pj7u)}Dl%@~S1-4O%{Hx?)njX9mInQxZc>17!Ko;K3gYy`MR?!V5G4>_JUvpFIyoY{p1&w<d<KQ|b&l<I^MQZw1sc|k-X$f$n<Gy(3MYL^`n5Oqce)lkk@|2prI7DtOqGy_YhJJFF+DI0CB8P4)$CoaJPmMkt<GVBnt$y%l{sGZ<V>1'), 'm0': ((16, 16), 'c$|HbZA=Vs9LJl@tjX$nAk95hcjCGpt`m1x?Q)kDi*&;&S4xG+NGG`{ER?m$nouiGJ#q;VCFkKpW=5V~wAq*!n90K{^XB8`MH_egw(qOo@B97l`~82tyxhkSFr9SYz~5Lb@W&A7hlewdlOvu<zgETVc?uk=2pn;8hFn-TeG1Ek0#Zf6BuJ$m^^76DRO-U1o*&GCSZ{jM!x$?zGO#R~3(29h=p~#s>DXvk=#k%5n?>XH`RrXYlONYh`QE;opMCk*%an}U3whI;&AYy;e|ovooXg<hG-?aNXep2~-j&1Gt}O1>XmRXU^RC^@j~**U$+JCb)NfHUb}Em9W*_=?C>Zas{Kn_Yo7lP3mt#dTKJ{67b+HU%RIr;ydWwvPy`{YET+Qc`Ccd0q$@@+-7k9_fVbjoRokw|Y+<*TfZNUs$O5<===os0Rh;xsg{+bkq>QZqu<r69P`6qwN1{GB$N^C_E+S0^aQH9WxB;{DDoa__<+w+xdUgiG2QshHtt%<r~8HWnPIa(lNC?gW5BA8+2EbeP%G@4}Wv&bm7NGSQs!%%Y>AMCDdou!<xh&jH<4^G=~XeHcG3mHz3^1j+aeTI<A%xQF27`c7MHlfjK%VfN_0PI^COb%m2FXfs>Ot(VF1y}cO#S6I^8^Wb{S1+2(d~43&O{aB&f22HzkM<H?Y>4NcPQ<eWAx{${cwkWDOo-*NPR^)C&ag@d4SBq7FfrOz{)dN{pa8CFqIs!_;kj-u11VZ^L;_ZLdoie2@JK7?i6(+py^2u($!-}&&k5qhk_gTlB%E{gKqr_waijK~L{oA&CygR1k|acm{N4E0^-)y1va8CLQDJuP=Z>{;ROPyMYv-^nPcyOq1=e4E^Z'), 'm1': ((16, 16), 'c$}S*TSyaN7>2#9%mbNax;eKs=UiLMscTIwJX9XCsm;TVOfzgrDN;%oWm=S?83k6P(^|Mph(abwkyd17MMhCUT@`eM4g_69@H8y!!gbRN@7@2t|Ht<|K|!;%JaRFb&`^>>!vA;y0iFevNf?7S!@zK=2A?hopFzQ>Uc=E8IeGKuvL-Z)Wf749`x3*0IhCv9(rPW23<+G(i}0;j$VKHsyvk_YS}A=76+5#H0rSl@IqWJD&|D_wW=9@hy;i;sR5HGAEguGVaKEdRkv0qQ(enf5+p1)|=&!)jlti07idXIu-k;3n<*__o57_wNt>F848=pp-vF9shbu?AVXm<*E*lps)@j~98F5;WV!6$#Ny(*TY+v7P=pUBWbGqoja0?u%u)5aT5HDAt^`)%d(ppz%3@)$mp$<W?3&bAi)^A_d;DSKSYI9x5@^cE2wi-_*>MI6}@Lt|+a>Lo#J$_!?6p@@9FaHi*AgNc!DC;O|UbhzSatr61c5aKNsa<y1Ok6l2QRlpA8A{vb$yc;V1Jy%~XE%ip;p0V@ef`jM14q7%waKs!-k137;V;nz^ZRK)K?6iG$En^3ad^~62U4JDLXIimt$mI6%T0Rf&VSRWI?sNg;S#s_gBuu1Bcv+soy>vN`G8Ej(N+mZY40%jQz#Zg7%wZ^1&7@Anl%KaLT>_6&5_qOl@>H+pjv*1ZaqX;Z_DU(+Hi;Q5Rxq|o#)ISpCbdd#_<OGDRgC&soY0CHOA*mqsG`oMqQR=9&b4m3%UL3(#wet(OvT7*8P``TrWtNYR?qxp*2r<CN!eYZpsqrU%kq~W%SHhO*>R|&7EmA(U=uC<=Z)2p5S*sK?EH^@0ZnjmY5'), 'm2': ((16, 16), 'c$~$PTS(IZ6vmav^$-|jUN-SEb@MXk-#NFOw|NP3GeXP?w|Prv%UjY#3lqug9z@uLXoA(u@{$Rfh*4Ddpr%kS5kXQB6<*3N(9<vJArKcm_Q8SkaK7(+9KPe`wi;#8N;<Q%xRH^HGgJS&nlrZ&?<K~?_zKwMQbu$F6PidS)N*FxgP7KaFqI%Ms!!rpik`OY?7!+9NR)FiT}EeCIM1t7`O;|QbxjH{4`%YStrDwLM4B|%C4Z+Ogqy7f-VWAq^^m}uE-Rm}oA`8XCqpgK%=ee@W3-Wicu$x7=JI&#`yyC+*np#6z+U0cx87owx{K)8AH;{D3f?<SEZwPPcFeI#qi&a)hFmev9Jze$H}id<2<{d$+qr`adwn=n=|_t-fGf3nA~&sd=|LrPr^@Kb;y@Wcd&-vgm$GoDl(~E5%nesE_uv!?A9pkg?-hJ=j*2RCD0P-V>P-^P@Ajw5;6tauoA%}YgiT6oWfbN#56)U6xNHmO-2N<H3>;^n*T%c+`7~L)sJBQsT;NM{!A8zxdoyg1(U&Tr-5_D0NX?}}6-P^SG#2YfRQNJKcAAe)GmAZ?oGjIn8zG`hvz|7C7<;-mLq-{N)HAFNWl$xj(8JBe-Snu%B0@HZmNS>kgTzQ4s{(kWmN33KkP(d^<3a#WVuQG=i6Bn0hLW66EcqdSw3@6bG;Nd9t&=gOQ!*JF%(Nh5CPBfZu$(_-C=*H<gBmGEawJsc`BAb%z?7$>ra-~5B02VaDGxKkc(o;lr`j+^g>Y``6LF*^;Y^C+R=Sc)`Y;Y`52Ge8oIUwE%-dtBE{rBhx{h<ZwDcL{xNl6xsn=4iiuvci{BQgM9vgAE'), 'mj': ((16, 16), 'c%03WO-K^}6vuZdDlE0NP^bIe9LQ2qH+6pGbUK^Mk8P=2TlkS5!Ilu1V5p&DA6^vA2nB0|Sf*s8(7{4P)QmjTC5lcZ9r_@HF2OJBV93Jg*8lPj@BRMo@!k^%{#~(Ad)O|2%VuH9dV~p+k;$XkWQ6P>A#5l2+w6QC@$mVEop*P97`4J6pDt@6Q)V^OW)(|$GUjtcJgd;M;4^TcOh~I!NV_8(za=V&^_|qyU8$tm5lx4CKWl;GtlxDqTr1=2>{*rrUQQS9!{>_NjQh|Q-jpckyj#aoZz(q$bTpZF@olV@Ps2`L2OK=_FXGK$5o<$E7CZB4_L_tGyYm#kJXZTk_%Q0>OQ4MPaW{1q0si8>G?gBt(IKJ1p0w@$9uC@h(v!uD%eg$gl*xQg2J^jU=K7A&Qj`8iwyi#i&ITE+^)kAvBkA&r87q|WC`UnWiG+?a1?5>nOljIJe4QhMx1;sE9I`Rmtm9%$G*_yk>GvubFI6*RQ8SsVVc4c6RT2`^JKrGX)$K;!PoKk|EuqPvWgtt=Se}x(<Ve2v)o@QQW;RaD)$|lpy9G3Q^px9lTf7n^VZ=p*QyCh{Vw##Iy_}W!n2ji9#i(KNu#yL<8b%6rw3o;^VO4JO@hTC1uZosx71t{?ETl+(@vBJ+mJKRqGGm!EshKEHaLu8j)g{AK@OuxZ>~U0EqiFHOGT@Z*ICEomeLOuI|7(nqZF{Sqs&eT!YZ62v3dJIl!w&qF`yccJtGF?%'), 'big': ((16, 30), 'c$}@2Sxl5y6vs)EHZ3jEI_xkj%s0RY!vM2^3<7S5vN$j-WrlsJ8XF5@Sv3l{)M~LQsWElIQCYOoL~JdnG*ncIwQbt8Ngo>9#5QrMOHCj8@arcgSi;gi^h<8eeK^1WIp4kK{@vXE-%sZ`k4=_18e*f^s9(UFMm-B8-uxHVB=zA``U)<XV;GIoFk%(BuvB1ois4`RC~pa^f|N0_?wC1@FHB(!Tb0mN%}z1u=X=blk*f-!-zYG$P{(<Lz?fdmrC25BEmF?JD>-P^vSX2DR*iJMg7!2y9hq82YL{?tTQ--AtPGb%a6DVadYuOrpBHE4HxxwiUZs|nY!y8<W^TT}lAh{N?tkdya=V$cTbGj>{=$rWu)>{Mn;&=jDrs0Hp|3fCy9ZMl-)`iWuI1cyt>$4*F~9ZIVhoi|(@0GTrajM(zj~asWJ%awEaUdceC~JK8R@VvxJAn?myH{T^T<pNo5sIhluV1miyyjj`E#I{-%mTa)$gFn<VLN-mqterHQ8P?IKyZC|6Ok+QkUV*?Nd42>B;2gv0QfBJgCp|qAu+fUd!^uo~E3Y50yPfy)%+;J5zaZB9n(lR&lQ@i-&#dxOrqPKc3r(GU(YkXCNhf9^ZA?dDQLX{>c*VohqW&p{7J|CpyS|PBzsfu(vXvo}@qy+5%{=l(VBkKC$o0*RjDFKPO*bXl9o~;9`o3BQ_bEE2XrSOL1jOIi9YdwJewlaYklh72eO#n6GB1Q($O`j6*rTG*v(0yR)PmTPEY3ay8p3bTjhJCGoVCD%n?{;FG0(e2^=prCLT?g^c4XrSvDM*jpCD)=Cv=alTVDin9~gQmSKDu^d;Hf-4CM239CJ_IQqM8qTImxtQp~;Vc>L<qDe1r}nU>FqWqBP<A_1^riXpy<On*!~iZOhA?Ig<EvNIu)mPrw7`iPt)&|5$&r&98_Nu|l&jcNsKS-$2WQtaWRY+!Uf{YVoNtP>&|O7uY5;E+$!T*)sme4@@-;a+I@bnsv_i>=6mOCBX4IhKOG^mXOzMevB{GnK)k;p+>KJ+}oeG<2lHa#(5jR}<JUEcgaFT+n1~u1WLm4-!Ce~w(uMH8<xkh|XCH#D{hA8>dS+d7?^3%~0{@7o{V4PH}9l@wkJB1&QR=}Z6JaSd>Yi|RB<jEW-F3*{WRn}lWT@}KxMLd5~sOWuK2E`tR;}$R;qnYUEqUd3CHqx=qF<Cny^$EW?$d`{TO2$ko(L2REOVDEr^kwz)Zj8ie857rKqnbfWByoN|)BVHWpR0+HT#pSAd)IJa>B5Pe==nZ;WQ<_M5YA|<z-NX?^d8eaFj?{v=d5yuk_66}RoJ9YYaCc+rawW$z(Vo-Qz8j_dAg5B2Y9g~!<TpSWbCo2$%uaH6O9Eiw261uks%Rd$c*#9!Ysbmq99re0%^)ouqY;IGOx}NLqndDmOOvz@)Sg<J*Q|`b)M8aG;9`quDLLPrb0D~lQfe#o65}8+2z!UZ|ZTZ7W?@p|2J8+pK1'), 'big2': ((16, 30), 'c$~GBdrXs87{<F~b2BOs1S~D|Vk<3F?k&YqKokLmp%!Sl*cOKasschlMR87n$c&eHi!j0AP$QS&)TzuET#VT=HwRv3vdp+SHxq}`=+tC$$#0+h(ZwJ!CfiBgf4*~mPtJMIbDmEm`hSMrZxTi?Z_FOv7<~MA88-d(SLmNVlm6*ZoHA=TkP?G#!fP+o&`af1Dpj1F9?hURjH@YO{82xTzq{AaTyA|KZ}XZ+zd4TYrm46b8_HEv5MQLoxn7=3Yos4msVB)Y|50^Hr^x6|)bV*@2*-_qoKEtiFDZb-NmAPMVwwy(R+=IS4e)uc#*)+^8ZraeIZwsVhfAQllwHYVcyhFiYt03e#*8O3^!dGvp6bbtWoB-CTtS`9k8@ko`K#ASU5tny+tYY(!p_jq3J$KaJeMz-7sB3(aBg)MQ*9Z`KzkOy_hxgi_bqN8%H+w3JcfF*`K`-ElPhh6MwL}fM~#8I9l3nJ*T(v}A|4!bap%ZlHZJsMV@UulWiob@%BY+lJ%TTqBV$W(Fy|WLd3Y?JM}1Cy?#`nz*NgQ|DfJ~&SidNQbxRUZ_>39Bn?gM)%MGHbP{rMzEbe#Z@bF|IxBFbQy0kRp$+0I(36Xn@dVgA}2-h45L%l^j?sN(odHmEqm!X3t{II`@_QtnIWs9satZ{@>pCw^)u9%KoIUmdy^M0N$+cSchsqr8&QcR`QNO4-&GdhL&CMxVftgr{N)-I(XUrLK5fRE+|ve_wAni_k!m{kq~H+z@y%l@S(JVe79*%`4E=c}l;`%~kPQY)-~r$ELwi;|wy$!rzAZ?!6Do~>hpP05|Z#oX^HB~ksxFz<XboD~HsYV-V9Z4*;v3t)A=oGlgwr%h_w(q%N+B<zl##I^zj1ADW$eWHe`{;v-6u1pQrI!gtgEaJwYLe^$XV1q?Y%WOHPr%mK|Tp%rTq_ih^v&SCF@&!iBF)H`@ulK#jt<HtqJ7DASzJ>H8i1{>8GhDP6A{c-(sT!VaFU1}*^4)xWpq85*4j%0*fMyqGqGg=dYxpuo!~NBX{JJQL3$b!OGf0`~>pOy9S7u>fbsB$mR&m7W%N27l7Ysqe^{t?B*`Q?5DCew6OSGrgsP}IkFQQk-odLa?i?JcYHE7gwK1#_~!g>46;e?GF-Fqq0@f<Wp3fU9&4F8Qm%Q;~${Rsy0qau(@5MhoCaO*5DN}z5*1e?;eY*$aBOQ&W)$jl27axTTGxRPX|RVnyT;=|HNZ)&VlD7XIG|JowG;5jwBGX%c~d*3N!+~DjuE+$5BNyxFmSR-ANWkQ}s&^SZNa?4W>OWk~pGlF*=D%vs?oJ|VllQ1Q1fj;b1__9YIOq)(etH7U1h-P!Tl9kyKmgPv?e6=%lnBSGH;$*s>{&+znK8j75v)pTDc#NYiB7}OuYb&jRl;_CYbCr%T!Shqeja3peR>a~+1+ygL5q*A|x%Ol&1*tM}QZ(*)mt#6*g~>1VfBG-SKM7ToAO'), 'fire': ((16, 30), 'c%0ppdr;I>6vwxm$ydr?BBTzWBFiHIcOemZlne6off6rQg<3@;!*n!fbegej${C#`AB|&?(&B;$s|;D<V|fUn$g2clx6n#JK`;VTVAoH#b;cQ59qZrj%$fPk{O;%6bI&>7b0w00zpiF&;%Ci9GPW<~S$k`%&vE-kJ-4pc(sJzw<o2UzN{^y5BZlV8<froQzO$CWt|pAPD(P=4#rSIpt%YBbA{&cgZv+&i(zq{-05=;8AHBVLOl>th?9d4-fsTvNRz}~64`@BO7EQ!dN>;k_)5aj?&a~tobQ>^TD}-ygpwEKlZ1J7Lz0#df_6bz%MgM*%#gQ|S*;ozZ?Z=Ox{ksf~ER<5RYA*Uu7gMO5#s!rZ1KRam|1g|9g$+gX9k>|mj<5Cb^Y<wI_*Nx@tPNaQ;s!_G0*#X65u>?#IG({{E8&|Y3|kZw`On0Eg6%MVe}XFoN_)szP1%B}lrM3h_v<*wUc;UAIEK_JOj(JbUB{8YiOjN^FpNJWV$F}Sfm128Z}#VGxGfL&iTyj5(irQ>O;rFl*T`wz9!zG!EQ{QIv|<(+%Un2<=)j;Ro?dkV4XK`7j<V-!sFb=ON9qHdI1?tvW3=Rn^$(jmj>6?$^kl};cQl6knae<}6qbr{M<g|&Gteo6nLc`q1@Ap$3JdI><H!<c`m>Yh$yq^{I+=TilWF@rp8ECPoKNr~Yqe$XM!DEhu`+<BIA8ROeW;Fi#hAYpYPA$AWVC#?n%W)92^wP=cYt&TnuR_zM|;w=%nL)b48tN1s#nc{Tjk_0@Db<Eg9`^(<ouEaub484i*f!mhe>HzB*h?d*b?bZ)lv^=y-aSRf-1rHs5hhZbFtv3jgoLzvqkhqim<n-iFKwt$sf*sA^N|V!72@nsX}vyHjy0ZW5KH;<ouqUMqjRqq1;sJHiclSJO;h>q$%AP>^uj*mC<l=HxcvPEcngwb7|40(XCbShxR?1)FPISD{!X{?p8zhWsIGb7~9L9s`=9gHlWYlM&FMbOdUl+yMpO1$Jlkr%nyh>J`h^&(3hHhY>f%A@HP1b38veZ7-&B$@>T(z#hC6q;(KnK<Ni$@{WS%+Jue|WRK{#OOZ^}GSm>)*=)A4M9P?0T9RppJ^ceEREGQsHF`K;kuL>Q@@S0?8=6xo;NQ$E!`=dmS+b(co-*U>e8wGRRJcEWhOSspR2@S{4`8!kU=gjv(Zg^OaH}mUU>?sMJgD%`x%$g#2P)os~RqRTWLw_mLUY1avw;k%$obh!+=O^WKpgXTvjWzRcI!>f4d=BUT<{L$=dTQX$Du#a1Jiec|s~vB6OyHzKPC<~TxQ859>qmT&bTUP+xuOf1&4H*uPVL%4*6wX2L<T;wUQ(-(Ot&8S_+PZGHK&8UQ74A*y2F%bz6<|c5l;4e6&r=)xDo%E{XeX~07L){R{'), 'fire2': ((16, 30), 'c$~GAc~I149LAYxYI4fdvCNq!k5EB@1r(MQRz)FESWuDBMdgq~&S?To^BiojJVPBN%nFT=l~A$_6;wo9L;<-Ji9>}1<PetS&{g)+JN;qptd#%wn|bE_=l6N$JJ0*PUlWs;^9>AWKuE6_C*Abv`*;!V^2H0#+s4zrd+7TAQAb<t3-O>A{C)I&b<ad^9baq;|6l(1D;MbPsfR~3g1HIW3NgBnM(CcHOZz80?H$yo{8BbFT!y=OP?ts9h21>KKS<|KpVNG56J6IbXei4Ylvk};LUD{U`3udcSnG=Z$4DwamQfjG%iV8Rkhy+72_bU^<$wEhAq`s<l>1xLwAP*O152pgJd^q;IgKg)G^m1U&E1IQyRR5|cuut;%hMcELaB{&qT0ur$BDjhG6HpoHDtxmty0pFuH;Teyb<p>;x%&JP2uP&+7Eoh6}R_j+U$ZZH2{u8p%t@`v66v|P&!px_$n^az{6iUiEQ`x1s}$v^kA+jC)2jwlY!Jg`gbb16)B@R-j&Whi@3Eb8eb==0UzVz$noW7{Hh#FcZwf9DM4s|2;$yW7pj&{p?=XcZYm~Gw#b@D3-jk@7(06`xdFD6hFj2eED%lFN_xLp4u=D2jGawwgcD~LTMwGQ(ryeY9|<bA;b_zR(H!%mBgqSW@)DjN3lkZBLfygWLHU^<m{7iZ8Jd(p8qy+Z-mgTrS4qCV4Sti}!P9OuQq$qj<;RbFothnClmysQ5-9Gg<vdj)x0+~Y3cY6_9s1UP_CIr9Eb7IUlrE6`oss5b0(9hXe@7sdt7KHAC1CZo3CY`oh*~<!$m{Hpja>JZQ0`?z#R6M;PQ*j!8JZ47khgq1Em>PoOf;eO+CHuvPcY*99u`sJ?MRJ6Mzxn6{i@aUT;2wiNwn_qM0ar=+H;@Ld?Ex*S-JuL^Qoigb@lw>E$7Bu2Wk~|kQ9b4IhyvJ{!~Rf!1Z19XGYPIx{UUs6azlv=zjXUYiLZ0r^r)Iou>n84^ytrx1i8<3Tn|CvNzJYcL8_z&!_onvH>qQAI)P;Db!bx6W~tyTw89<w4&VEoNBo_H=HHpIE|xVo*7-cg0L7h#DL$hJ`7DuvDh_@X!DO#;O9Z{EGdPvttpmUP$aWLEj2@JKY=szY>cv7vpSHQmolO24`?q(y?Uj1OL8F@r=2Z1FSjJ$ej<hTW~ihSjQDwzN3mz|bTp+Wc-&kle8j%%6FcyMIGe9i^<^aavn<JzOdwq*G2+k1_);9^%<Uba3^a;8*;R(_!400YR*D{$@gyUWd^ZV&E>k&RKgEEzdBcRF2v_QY?I?@$;$cAwy3SG_wH2d%Sb#eF5NAUa6u3?1^qev5bGJ9(rwYC}Vh(qLZOHYt;{Hj|ncfnSWhE_5xukv_#|E2`WGhU`TWU$7@cB3I^yUz5$NF$P$U*Fw4>=d@N@eCYs*5u4_L`2uWg3UV<YbBtXRR1VW{`ws9`a`%lA*)MTNg@BtS{0LuQG9%iBUd@(H?vkK7;SYJ31ULL#c3l_Rn7$scPo'), 'mushroom': ((16, 16), 'c$}@1TS${(9EW$&MK{_(lrW-(W;&)NT2spgc_Ad0xpYpQm=r4J=tvNebfI{Hz$_#Wd7KJaVpK*aG}C#2g1}O<K<#8w`@Xpey7~0=2|<wPMK3&e@AG@#Kkx5VDE|M7P`WeGUcf}hB|dfJVe6?U(0e_r^@r<n`PyQ@+NfvrLNvFvO3L={T+vspQy@Gm;#>V;#HLupMjiKqH_{WVVjxJx3w<1#HHu|(rXJ)Wv}a(yo5D=9PVy7D7vfG=h~x*V=?)Fx{pC!Q9&7)~IH2A_Z(#=3;#6h}lUS(9#MYXIqbUhj^$A8!YxrQ=%kUYEoLPA;k|5=VKN*ipOiY&;uxJBhUPk#r<#EYR#!+v?-e6?D&VW##$hYc4d}&H2W8Y@kKdB36vev{<x|+doe}?v|7>wLOSM(;yOTlVR;d_e_(VW1%IhC>V5m?KQFnTkc^w=;4s<N=vq|kTNm%csQv1t6TMELMD%7ZzxQTDB7Jz{elVtG8T4({N&)(cuQD9wqXzsiL5mXU7#HhMKa^o9BIB62IX!o&Qm(cx$?;E-mvH^m`TB=Xh}%21R)+&Rm&Q%P7FFG}}MmFH^<T}Nl6C&HB&=}z%W)anpw^~|-TAyy|NUN<mi((<DrhvMu60=(RKbTyZrQX|LI9yA}>4P$LMM;^+!Mmt#;c?1*vn4~UD-a5y-%51Wtcm4H--kwXncv4jc^WzfJODues5WppHBR@~xqw;oJwnKKi$h=d;x%g9NaZz&Z<5(V>DJd#ivBMRW6^OIbIHmJ`<3jT1J~A`)nu5~&RsA7h_6JTJGFI_3Zw6oDbO`@+e*u<#*(?'), 'flower': ((16, 16), 'c$}?~TS(J!6vqc$ERgKM9t^e2u9TYj(3+QUrE^~LmX-)<YFJ4SLL^qAFzKSXIag9yh6tGzK@XB7X-cUnR$z2x_ONE=1>MwbI``?H!DyNG(t$6W^X2zF=XbtGB>KN`z3LV!_0?GvpD&@HP%(=$=ZeV8I?h7co}L~oQzmAtMy%5Yrl-bcbKA@WU_!6^!UaX?oF4V}A7C?$fb}Djy(-L4a+!R55@W*&jEy-$evHwk(=hW!=rhL8_+39R(2wm~C-3S~(beyxJ$>6Oda?uPKH|^o3}2q5ZQyf#7TU%l47y$>r)KOuOePZsZ7YKfM;Wb6;)U3Y_Fe1fka*J?;=yx?C-=55W4JDbp|*TJwLii*VzBF*TH3H$jOd@L(BD0br79g$bs7`5(-^N!7m&edO&Z!enJ~}|(-tmY)Hv+W-uY6nNRPg&hW_SqbZr&%wQ10{s?au<(buA6?EOO+ALLa>*SvS=`}!TsW?_aAvvnAQWeBrv0*l~(?}xVw-tW&yIVB@CH~ycR)U$_3El$DN$Ianw+@)altM{^Wt+NBaBiSEmdW@aRsm?}T8H~JKihHc5osTUIA~HYJUPl!sAybASD-#o6lxXJ{ZCOInH5m~%cOq4W;I!3+#p|6&Q0^u+@0WhLw=-d-Qo_|@Lh~fJ`no&(X@$QF!DW7eK7eFR6r#-{BGsY9D`bfLL?mh=iK+}Fx<t%siN{|(iB#-CChROzh9Xx-BflXdygZ1g3MtW*!fa(AaRuS?`nl4_712f!YYw;}S4I${lnb7OkZ>gekAth&6z?@h`vZ!xq89'), 'star': ((16, 16), 'c$~G8-%C?r9L7&cm?T0(hzYgIQlSi#%8G()Ai0`0cXnL<s?F3g=Y@p?-34A$SCNnuilOeDv!lxtDU0wQs4lvzzzY*>IQGlgwyaO5T^OOeFzCH`FTU^RdEV!FUqSePOL@@3lY1@v3tPH3li3$nnDIC<mgKHm<D*u`qQ^vZxPmY4)^+hG4VlahR1o%55|yi2&}wNh6{plNoiJcNoQ+hJ#ogK>d`cS;kA;BOOjNnRqHO2gqe^aAcH%JZz-io#`PiNnz4z`ezIt5*)MmnJ12NggSa~{&!#0)&?Ywp5<L|8`G}=I5w29AZ6H|R%D}3H&f!VQJy4OXbs*Si>&GXagBs`Zub)c4RAki=JZN$pbsFmqnk&**j|H_k}lf}H|!Y@liHIaei0zW64`Jr7#IkkzHyH59)2)({eK~CD5UG%h-Gq2R^=R_E6BsSq-Nv$RR*q+>%Uv(fI-I%h+!Yu-UiH@XCM5`w;?$F<$M(@&^%oUqz=TMH2l2>k55qjoG@=?93-)zurAt+bryp@Pr!^}umN`8L4GnwBni-c5(#DuP)iuj(I2)nEJuHR!pS^GbqDJdl4y{dO7@u{yG=Q#t0+%yVuGce`}L?+vb^oxY$M$VV+TBT86wvV9ZWX{`3cWc?IdGU6E_;feEAsa6rx>n6^HlF2!c84STvs30fxGjS>J=Ykz|A+qtXR%)2'), 'goomba': ((16, 13), 'c$}4zPe_vi7{)(>f})j|)n=)D*0$#M?VmJ6BXP`Crmk<B`=+w!Xk8)-+dU*)8?2emrp<jbgSr@9?4n&Vl7)Ea(xFSIyaoLQkzXGLgJ9Nr;o-f!&%?v>K7z3GI2#V&GSu;xld5xCJjnD&AH@MXrJ##cw1YElYfU;H(MWdi6sqFkaY$kzWM?jHBc-(BYSRBx<NmcF=3*Y647pL|7G^G3n2MYr6OkB;pT%}asH$<f-ArLPfbYm2VqP1gomQq~iAl}FSigx5aX+mFfxEJYtHG{6G<;4Ir9p}LsFh@|$oLfn*<r?_-$lEYVOw(@0h^AeH_lU196X45kqo+u#`q;adD*1F!tEZB{PlhwC4x*0NaPeJ+Z!b!C-?F!(M=(IoQF|6nc>a~e{!UU>CiC^7E<R9vt3qUb%w>bSG#raV=V_C7FinYVm93P%WLMMufq3RkCN_dA?epV1f67io5*$>Ny`mPD9yij(5Pi;BB%ZIPSlCJURO28#@zy+%6Y!8t9&UJEBO4fsAXuZsRJwXw|KXdVr#9y)*F?tuV>kOk*m3fZRUD1H{*PKmFC-OlFjG$NJInw-Q%~*3%p-eG3od1$o&cFsQyL'), 'goomba2': ((16, 13), 'c$}4z&ufwa7{~2WLOWEmwK7I8zSCEimiBHl2_vI6rq0*B>g#AwLC|G%h;``H!9`#?W6f>y(h#@hMu&nTs!NxO*s4Qy2%<kAV$=vJg7HZV)}j6Cf$!~kK0MF&`5FwXm$Y*$F7tNQXj!oWEf$6}ALEL<rmQN{AM|dRlTNggk4h92YfWQ{gN*8>y?NKVjDZfBkv<<cyCw7<iP5mgct}K#I=B!zh-@*h%D9^Fa@r%HwMq<jILL)0ZiMaR!cNj!0H0XT740ww8jSxiQlVCEB`l024{^S$4Y%2ZRBuG6+f?fnwr%F~Q=Nh;l25kbZ`!fUNX3pa5qB{itL~|}=<l?#`06&-V=a7nkfHMS9!*;eEIb*eq}rHBI2i8r;TQhgl0MT(vCqv+kCkG4KYX~$uV)1&PdS-A>tX4I4)14Jd^|)k=Asn0lJAu{w(qZ>=K?nLh@C=rGntcn7(CIywV;`tB9I9-lIt=t78Mzd*hni*E=7*4=%c%_j)muwRNj=A_2YG!uX80XCXeIUYg+e*v)KXo_=unH?o@r4;(Jw<mu051sSRgnx6#1Tr-xMLbiU0`b6NHOe~x84^Y@Eu&iw{%1^fp'), 'koopa': ((16, 13), 'c$}S*T}V>_6oBt*PttQPe5pnoR*1`O5-L|(rfEf6sc>_OrVpc>L2B6zTFXI%(@axBRGL}#1O6M*i&?ZRF&0^5J`8EDtsgX+#@DbXamDPwc{%5NADqJxgw-+j%uPd63&MYdKQPA9w*bqbMKr3Ibve$Ir*X`(69|OU$H)68>1`^H+R<E_#o&PT55F{n=dQ%)btx+T=$>s{Ik=I9;Tq<LD|zQK<LxeB{8mL&yj2pJzf;C+hlEZk@U*>%C!J;#u>wXpo3!(K3=WZui>atGwytsJA4tUAUV<f8!=}vw6MfYb=4oks)WD&7k$sMM`loBL4;7JpIRV*~yT<W;qHm?<a-POJYG-b7ioNGVvg|74dq#4c36!=NcolR~=1{TQq>i}TRA(vv=gqtcx;cC{5!XwZ6q}mlFt4lM74|7;d~71MK=aqzOi%W6wbwyKn~`MO4$|w?WXcL^9%drl(4)60i7!n0=WY4v=Td7W)gz}c-84|#p`+?S4i|bXcotsc3w?^ni&`aB>2Z9%ZQ;v!E6cxpd?$pLIerifzsFnn`XVAL?bkBXb%GDw$C>T1vOPvvH5aE4@U)qkymo}7EgM#PzX7TpA`1'), 'shell': ((16, 13), 'c%03WT}V>_7>2!w2%|I;lCjj3{w84}wB}joY#x8MvmLid+hEAlR46JC3;PjjNvRD&O)*-;N`vV{E3%{;FGe#Ff{?oFCZZxV!HZhp#nb3w5UsBJ?w^;3_j@xk{;$g_&BoLzar~i=wkJ+nA9<<nHKTLt*jBQGf3fw$3f?h06=x4o<kwQzl*jItVm4H6#5E-030Wwr(WcGVua@JA)Zibtk?+~gsmDG}%y>99=|$I3j2skk-qzzDQ2yX^4i=yW95mf?P|{LJbJT--T*5tZ1WV{}(n&$%*^IMa!7*qfvm`f_v30M8>Od{>6(e;$GQvp#?;REUeFMs<0sE+o5|YVrW#hl=qyDBsX>)ms&nnYk?QvikwxEufumx+$KU#omuoiXDOhdRHO+zkwTK6IK3sjF7uwJ&M_}J1svu~dfUyET3Bpre(Ip!^xIt0Xa146r=O!FqJH*6?F0!p8mr;Aahroz86=Hf9vCze@Zl}nKTT6HIKw?x%dBURTbkh=9$_KIj53n=nwd9|{@$1m@A5uf|5N4d?)I<WNNHO`Ax#PbI9XUZ^M&?9zMa6Q^bf^RIoi6gniv_CvIe43fq1C|r-SzZ6c_oUSi){@*;#->Mb`;&X>YW(YlvJT|2t4_z{e3;pV2(vFIc)mEvt!R+0f%dfAPf?*KMF'), 'boss': ((25, 24), 'c$}@3YfKYX7>3ERC1#mF7Bh{B(Zp<v8&eS|y-?b<0u~f;Aj(ZphYC>yi4zbJwG;#j<x-?_Q52a>$AWWWl!$`E>9_?EoG>K7xOqV+;+RgKRZRS|OhERXoSZ-3IZxj6e&;)8X8#>40#&?RZ~R)trArrhL+YgCL-Sc|D)ixeOD^?o4KUJyUK8@aG3<Pt*_i8(G}V%CPHkXh_!iZtBM_L+m@;G4(nZX)o<~0qi7nZMEXx`Poh7N?dQx1lmT9xiro<>cnL%$|K7L^`?wLl^iD2vwTA@spph#PYJl!05iegHPXdi2a>-GHhV+7igI9v`$aoP9@J>14kFGOyzMrx2viBY3lO|yPEohR4h<njS!1wPakZldhyRyHSDp~$j9en>{mqk8-jHX;bHW5rensvFBE%>5~O1C^OuXijsZQsd0+<DrN?f0wKIe#GkKuNa9obQ(L5?6kol+79Dj1r_H)ao_#w4x{#{8UE|VxJ+YD9cu)0$MS51v#Ct?GBK8-Oc!DiD5Pts3!5lw6wyL{u8d%-ZV}D~B?on1alfgE!J&?E87o~q#&Vq3IFb-#L355fAsI>n4gU0++zC4xj4*x)!el9`B-8nar8wm}uu?B#TZ)8mgBKqy9KXh=e>#gf3(UBl>A~>?C5qjajPQujXCt^LEk~vooBaP0$1E9DeWxg{Ex`AfJBn-(_9+5(9}A+SwCs(XGnEC@o{6R^*PDPy8Qz+8-08f|pHBvPhS8*^kFb;5P$erE7&yn%?sD99j!3mOY)NxqVCa_#)xpKQNcIP>dYxNxIgg%>aylMd<L~FgH1^eCuTc_~Y)g6B4wh*w5G4u-(Ftk2xM$KeK4-=|ERoD5W&cu+B+I#bB@rI~VN%nJQY%NUHAk$qM4BK%uy+A&JLl8WJhA?HHZO|WR4*!YYY|O1qxwh~ks(gxY!YxbEfC|ghp4npNMgmDXgo@3^LK3jA<)E<us_|O@W|kCIo&r)SUk;)8iOwn3fIw+?Lp+qkGY)c$KLHClQ%=G&)bYuj1@)IIgGw&G4;7Hmc-kzKsa+kI?kU-p)k&an>n7eXV}w{<-~<}IYE1ce61F7r?mpjX$^uzOB5*<c&ExxX39_<l7g{`moX8Jzxy(7W&6^ZrlL7T$$=;_Ne68SPL|O9pn}oo{n%<m*cuihQ-5Jn_B(?#aJ%l%q<r^v5fY?Y%sR)<@DH`4$>2(Cv^h}+9C-SCfSUe#llKZ_S|Q70#JK2WnETA1Qvd8e9>Cobt2wL|voFG){*j)sH(GVC4E2?L*d|%CM(sjOT<lwOno2Xco8iiJgB!8?#Kgt=Qgto|<Na2iyf8A%V|dy|e%y|?W;B)_=2EzX80q`uMLSY=#G3~FDjKuAXetV){b~_?)!B3whtPKI^rSfr?d@F53!^p9i#s`?ROmO;lE0d+LQmQXo#`!bCCPgp$J9P!Q@6`=(v0_J%zeFQr0XW5_gc779M8j^dK$kEqSN&6U(E{m*SY@yvl<_B'), 'cloud': ((32, 20), 'c$~dfZEqA+6z2D7Vxk|gQ6U5{#H2<=qfICT3ld&@iSmJH!Ur*?hA*{+6oRw`yU<d$l$IiE=^NX2+kKziot-=P&b{+^&Yjr-nl{#g+~nDL&3T@4&U5bUjvd=ueh35r`ueY<{lm|&%`jVD=gwciY<AUh)`Uir_ywIeNr)@V|IXi#q2*P?>1m+u8*mNWAUaCAf3V{)@)ZxCe17Dm>!B3wVlH0H$G280RphFUt&8IY_Icmcp_k6jdDrRZN!~#!{Q#>42a4*jP$=R`DrNPEAcRl%NCsYiW9JKN=<GUW^J&$3d}bbZGP7_we-qV!Q4zxWf!`6t?UFG%4jn_=yZc^9!`S3Qc*-CyIfT}5h)c)UI-UWWd#gV(I^jCpNR9nx{)LqS=2uoxml7fj2^zl9FafbBLO_gKA~X`lm<YtBsrC%AV*<}tmcQrHRpd+VziL73DbBIxd&DghD9swQ4IJtKK^V}{#Mj0?vuJ5DQ5`(e&GX4+IePqSt6}GR8~254$UgHejLo}+=lKmC%qILn0;`c?xxTbL`{>gS%Uf_n!oO>8JH?Okt_wxyVZx~c9oJPS@tJEq)^oPNy9Grej|eCuY)oF+wKBfwJZ3et?LL5s>3PeqtyX?lT4?IC)u3g9XM0W*7E!|ki)S@##Bbs~q*(Kl8oc@T9^C(H&U%<V$L|QLT)A1N{Vhm5$l!h=*6K55YZz2Cl!kN%;ZvB9W>eNIf0J^fZ4`^k`3?L3XfBIv*}=Kqe*88(id71EZ7PEt4Vp))7|h;KK8l`1o-TTC-a|7kLDYk%+(P^08<)77#NDtS8Xg(lbPjIZzKa^=b1S=sizDNhrJT+W+`+w)2Z!e(Mv=H~%`BlimBGNH0@f&}278^qM={vHo>5Q%&5_^AzX_ja_{5nrn`+qK{xRmNF7D2+VQ999p%sPi`tRfWfoc3W{5Q^Co5ab!QFQ&D#+N-)_^Njb$9vKkTo&j~KgNlRSMbyIF^tSSL7nGGk*Af2JVCxG*Bn&cI!=A_?WP)bzkdL2d-h}B!9#dlmNvic@kRWSUc$-CX`H@1h71j9k@Cz?;;CE{KTqWF!{`DA7acsTDCAs&2Kht!{Jjp5cO^QyPNS3dfY;u7XUqE{f8%+-U!ao*l@P!FIgRNmP(rl#*7zGp`p*6_LG`$e$&$j77yUOVH#C-)N+?t%>eSb*a;{%(yFReJW$*HAT<E^^T&%(22~<c-o^o~RogDoK*e=(rUjG0l$&Ow'), 'bush': ((64, 16), 'c$~FY2~$&76pmV}bpe;EwG|h{4x$c1$VOI>$RZe`h#Q42AhzQ+c5~MRvXX?bxz%mP>5NN9MA@?P5<qIF|LN<w_d%3^)<JzU-`u?S?m72--#Pc(7l~wMSL*s%Se8BqGc@Pdk`1$GY@eDY!NRX3@3sC+ul8praQj6)uE*-&?x{nDe&svIk-Av||C2_v_tc`ZuLkG3Dv>T-^3L{0E)?Tl_-AxHtH#a22FOjTuqJo$N7rHX*2P$~NrLv?diaLQ;2q8v5i3N~lS(YlT)<-}F&&yV7RE8HSOR;X3eCX+f}W4Ift@Hnz8(wLy*-zU>AmTA4&1#JXbJ2@OR$KKH%7n3Z+FZeoxkOegE)J=6wc?x@Wph*UCH@-1U*^?%dyF@04uUmP`0mXN-S%)FM$7H1DySPalTt8at~?w*z{bFiqmP>s9y9|4wgGLXnI(V)<`jFrh+@HgF9q^FItJycZ!jrSpLy8Se`i_S3}k4ij|{dv=~?aEkOHA9XxRr+Flsp6N=#IDTBH;1y#q?Q{vcUNI`pFEyb;dWgs8+Na1+?^>7Dw!qaEQsm?-Nx_Jm26?3Q9vpwVJE=6;n2CktZuAMDHexe$*2<31^Dv?_|ALnn?VBv-j-xF3*{_c()f}hrA_1-$FgMUoJ`JaE9jkeKUydFEF`|x{LDa`f8NinR~&xY-BIqZY^xZJOTGh!4qARbqqQXU7&apiFdTs_rr-9LaeTT>GDOEcyoWh?cJkO|JP0oITn{+AW7hSjh|b+CoY;2Ac<I#_`Y;Ro#hRSk_f`-5t5s%;Ohj#W~v7m(g%sA*jdw~&vvF+J=-HR{^eQC%3(@uC2pfDXHlZ%wTK`L@}#XHC3rUBvsB2P$0X(Zd!hq}X*haaRs&AN7y{Evy4_IJ>n-Q+|S#+m>=4Cw*pgg{kKV#5rh0{hdsle3T0}X>N@e@ZHTU9J!YTOI!=rhz8e$TGX7Ce-Qqg3YNn6^cde`ts@55LkgIiR?z-0g*UE&Gb)2`M2pMM<?sztEywcUh{#dr-;4!Rhp8JS@O9G}5iCJdK!e6xS@`j8F6EwTnR3Z$*g8mB&^udL14lR?wtg+v8YTE_iv;`68Q|=tJs&gT%o8OJ`!jLrc?B-@7K^zjTpm=y5+XmNO4#H1xG{DBjV<rbe@W&%6gH;e`fvl>(L$bYPfU$7e`WJJXdTrM^7-hE8#r&aAM7C+EWLXC)RK$Kw@cvdGr<wiqA5hVjTVp&#3{N1)_{th<?%i25*T--=!4d3?3CevWed*UFXs1bZB{F%{>-EL+fD0~!ak&cQ&7P}`nzKJXdWS7!;}YMC%$jljFs8*W~4!uJ{32Db@23;!5P%?xNJk)X+0^2Ge)D3Gkz}<N4j?kG7dgxC>!pG3N0ZW@6+~(2=P758&dQ5xgGhNuw!sV3iv*8MRvdyC2oS0_ID0(RFa*Rb9M@f#Coo{91ezIsw>jK7R@6&Jvzcik&;C<NOg4ORxQ%<zWiT3(q$5~b?=9Jkk$yxc|L3rHs(>zq#Q1$JMm++?<9_V6t+=(*&OV*UC0(S;yTg$sDjV+#1-SdWTHQ2M{^iQ(Z8ro0*oi=<BrpQ7nHQNYJ7eUkApqq&q*6m2PK-~*{}+^uuz?~1}bssfgYAeCCDgR{Z{_QYSQ`PL3p209}Y?r+(rKKB>p+$9280Xx6$t{ueguv@M^A<$IE>&AJg&Yc~!j1G4U7Y$oSgH{CPYymunDXJwS?Ps@IGCWJkTl+M~q9M>>4E<;~~fnw&Xk@KXH*sP>|2(PvaT1uV`F1KBv<Z9dm(0*P2eAELH0URMnEurvWjko6<#GyMf{2Wl{j&e21bA}FgeCTVfz#x8XIy@$?Laes+^lhz%|8ILC?3CWyZ=k|v8ERQ^w$u`qtavns!6F$VcQt%pOVEy+M6ntdoiaSz<1J19})V&Ydnso{On{{h(cl0Q{BStjSx2#K`o;4))y$P_r%j$yl;i*t2>X6rDOwPe`Few&UBF5J-VgEKH^kVxz3A_gpCSnyizYY~_K{-FK*|(cJPzFP7`lS4;E7Rd0{07(l*^l<oDzuMO^RaDYZvy`K9vaQl!aq#k2XPbsMoE6g5i@gp_Dp=g_ccuKGub}}`Cz^#;1f*n(zgkNCt~7ohj)vJl+(Fg#PjZ;|0kVe<STv{Ui#1YMeec$|Nj8*(wN8')}
SHEET={k:pg.image.frombytes(_zl.decompress(_b85.b85decode(v[1])),v[0],"RGBA") for k,v in _SHEET_DATA.items()}
def _recolor(im,blue=False):
    out=im.copy()
    for y in range(out.get_height()):
        for x in range(out.get_width()):
            r,g,b,a=out.get_at((x,y))
            if a and r>g*1.3 and r>b*1.3:
                out.set_at((x,y),(g,b,r,a) if blue else (g,r,b,a))
    return out
for power,names in enumerate((('m0','m1','m2','mj'),('big','big2','big','big2'),('fire','fire2','fire','fire2'))):
    for l in (False,True):
        frames=tuple(_recolor(SHEET[n]) if l else SHEET[n] for n in names)
        NES_FRAMES[power,l]=(frames,tuple(pg.transform.flip(i,True,False) for i in frames))
        PLAYER_ART[power,l]=frames[0]
mario,luigi=PLAYER_ART[0,False],PLAYER_ART[0,True]
FLASH_GOOMBAS=(SHEET['goomba'],SHEET['goomba2'])
FLASH_GOOMBAS_BLUE=tuple(_recolor(i,True) for i in FLASH_GOOMBAS)
goomba=FLASH_GOOMBAS[0]
koopa,shell,flash_boss=SHEET['koopa'],SHEET['shell'],SHEET['boss']
FLASH_OBJECTS.update({k:SHEET[k] for k in ('mushroom','flower','star')})
FLASH_OBJECTS['life']=_recolor(SHEET['mushroom'])
_original_tile_art=tile_art
def tile_art(k,theme):
    theme='overworld' if theme=='sky' else theme
    k='?' if k in ('M','star','life') else k
    key=theme+k
    return SHEET[key] if key in SHEET else _original_tile_art(k,theme)

def tone(notes):
    if not pg.mixer.get_init():
        return None
    a = array.array('h')
    for hz, d in notes:
        n = int(22050 * d)
        for i in range(n):
            env = 1 - i / n
            a.append(int(2800 * env * (1 if math.sin(2 * math.pi * hz * i / 22050) > 0 else -1)))
    return pg.mixer.Sound(buffer=a)

sounds = {k: tone(v) for k, v in {
    'jump': [(330, .05), (660, .09)], 'coin': [(988, .06), (1319, .12)],
    'stomp': [(150, .09)], 'grow': [(330, .05), (440, .05), (660, .1)],
    'die': [(440, .12), (330, .12), (165, .25)], 'fire': [(700, .05), (250, .06)],
    'win': [(523, .12), (659, .12), (784, .12), (1047, .3)]}.items()}

def sound(k):
    snd = sounds.get(k)
    if snd:
        snd.play()

# Original GBC-flavoured score, synthesized in RAM.
SCORE = {
 'menu': ([60,64,67,72,69,67,64,62,65,69,74,72,67,64,62,55], [48,48,45,45,50,50,43,43], .19),
 'overworld': ([72,76,79,76,74,77,81,77,76,74,72,67,69,71,74,67], [48,48,53,53,45,45,55,55], .145),
 'underground': ([48,55,51,58,50,57,53,60,48,55,51,58,46,53,50,55], [36,36,38,38,36,36,34,34], .17),
 'water': ([72,76,79,76,74,71,69,72,77,81,84,81,79,74,71,67], [48,48,45,45,53,53,55,55], .24),
 'sky': ([79,81,84,88,86,84,81,79,77,79,81,84,83,81,79,74], [48,48,45,45,53,53,55,55], .14),
 'castle': ([48,49,55,54,48,51,57,56,46,47,53,52,43,46,49,47], [36,36,36,36,34,34,31,31], .13),
 'star': ([72,79,76,81,74,81,77,83,76,83,79,84,77,84,81,86], [48,48,50,50,52,52,53,53], .10),
}

def build_music(name, fast=False):
    if not pg.mixer.get_init():
        return None
    rate = pg.mixer.get_init()[0]
    lead, bass, beat = SCORE[name]
    beat *= .76 if fast else 1
    n = int(rate * beat)
    samples = array.array('h')
    for j, note in enumerate(lead):
        f = 440 * 2 ** ((note - 69) / 12)
        b = 440 * 2 ** ((bass[j // 2] - 69) / 12)
        for i in range(n):
            t = i / rate
            env = min(1, i / 90, (n - i) / 180)
            pulse = 1 if (t * f) % 1 < .25 else -1
            tri = 4 * abs((t * b) % 1 - .5) - 1
            drum = (1 if (i * 73 % 127) < 63 else -1) * max(0, 1 - t / .035) if j % 2 == 0 else 0
            samples.append(int(env * (1100 * pulse + 900 * tri + 350 * drum)))
    return pg.mixer.Sound(buffer=samples)

music_cache = RESOURCES.get('music',dict)
music_key = None
music_enabled = True
music_channel = pg.mixer.Channel(0) if pg.mixer.get_init() else None
if music_channel:
    pg.mixer.set_reserved(1)

def music(name, fast=False):
    global music_key
    key = (name, fast) if music_enabled and name else None
    if key == music_key:
        return
    music_key = key
    if not music_channel:
        return
    music_channel.stop()
    if key:
        if key not in music_cache:
            music_cache[key] = build_music(*key)
        music_channel.play(music_cache[key], loops=-1)

def rect(c, r):
    pg.draw.rect(s, c, r)

def txt(t, x, y):
    s.blit(font.render(str(t), False, (255, 255, 255)), (x, y))

# HUD: user-supplied pixel reference, converted to paintable color masks.
HUD_PALETTE={'K': (0, 0, 0), 'W': (248, 248, 248), 'B': (88, 168, 240), 'R': (216, 56, 24), 'Y': (248, 216, 112), 'G': (88, 248, 88), 'g': (184, 216, 216), 'O': (216, 160, 56), 'w': (216, 232, 232)}
HUD_MASKS={
    'MARIO': ('   KK KKK     KKK   KKKKK   KK    KKKKK ', '  KRRKRRRK   KRRK  KRRRRKK KRRK  KRRRRKK', ' KRRRRRRRRK KRRRRK KRRKKRK KRRKKKRRKKRRK', ' KRRKRRKRRK KRKKRK KRRKKRK KRRKKKRK KRRK', 'KRRKKRRKRRKKRRKKRRKRRRRRK KRRK KRRK KRRK', 'KRRKKRRKRRKRRRRRRRKRRKKRRKKRRK KRRKKRRK ', 'KRRK KKKRRKRRKKKRRKRRKKRRKKRRK KKRRRRRK ', ' KK     KK KK   KK KK  KK  KK   KKKKKK  '),
    'TIME': ('KKKKKKKKKKKKK   KKKKKKKK', 'KYYYYYYKYYKYYK KYYKYYYYK', 'KYYYYYYKYYKYYYKYYYKYYKK ', 'KKKYYKKKYYKYYYYYYYKYYYYK', '  KYYK KYYKYYKYKYYKYYKK ', '  KYYK KYYKYYKKKYYKYYYYK', '  KKKK KKKKKKK KKKKKKKKK', '                        '),
    'LIVES_X': ('        ', ' KK   KK', ' KWK KWK', '  KWKWK ', '   KWK  ', '  KWKWK ', ' KWK KWK', ' KK   KK'),
    'COIN': ('  KKKK  ', ' KYYKYK ', 'KYYKYKYK', 'KYYKYKYK', 'KYYKYKYK', 'KYKKYKYK', ' KYYKYK ', '  KKKK  '),
    'STAR': ('   RR   ', '   RR   ', 'RRRRRRRR', ' RRRRRR ', '  RRRR  ', ' RRRRRR ', ' RR  RR ', 'R      R'),
    'STAR_X': ('        ', ' KK   KK', ' KWK KWK', '  KWKWK ', '   KWK  ', '  KWKWK ', ' KWK KWK', ' KK   KK'),
    'BOX': ('     KKKKKKKKKKKKKKKKKK     ', '   KKBBBBBBBBBBBBBBBBBBKK   ', '  KBBBBBBBBBBBBBBBBBBBBBBK  ', ' KBBBBBBBBBBBBBBBBBBBBBBBBK ', ' KBBBBKKKKKKKKKKKKKKKKBBBBK ', 'KBBBBK                KBBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBK                  KBBBK', 'KBBBBK                KBBBBK', ' KBBBBKKKKKKKKKKKKKKKKBBBBK ', ' KBBBBBBBBBBBBBBBBBBBBBBBBK ', '  KBBBBBBBBBBBBBBBBBBBBBBK  ', '   KKBBBBBBBBBBBBBBBBBBKK   ', '     KKKKKKKKKKKKKKKKKK     '),
    'COIN_X': ('        ', ' KK   KK', ' KWK KWK', '  KWKWK ', '   KWK  ', '  KWKWK ', ' KWK KWK', ' KK   KK'),
    'MICRO_STAR': ('   OO   ', '   OO   ', 'OOOOOOOO', ' OOOOOO ', '  OOOO  ', ' OOOOOO ', ' OO  OO ', 'O      O'),
    'MICRO_M': ('GGGGGGGG', 'GRRGGRRG', 'GRRRGRRG', 'GRRRRRRG', 'GRGRRRRG', 'GRGGRRRG', 'GRGGGRRG', 'GGG GGGG'),
    'MICRO_D': ('ggggggg ', 'gwwwwwgg', 'gwwggwwg', 'gwwggwwg', 'gwwggwwg', 'gwwggwwg', 'gwwwwwgg', 'ggggggg '),
}
HUD_DIGIT_ROWS=(
    ('        ', ' KKKKKK ', 'KKWWWWKK', 'KWWKKWWK', 'KWWKKWWK', 'KWWKKWWK', 'KKWWWWKK', ' KKKKKK '),
    ('        ', ' KKKKK  ', ' KWWWK  ', ' KKWWK  ', '  KWWK  ', '  KWWK  ', '  KWWK  ', '  KKKK  '),
    ('        ', ' KKKKKK ', 'KKWWWWKK', 'KWWKKWWK', 'KKKWWWK ', ' KWWKKKK', 'KWWWWWWK', 'KKKKKKKK'),
    ('        ', 'KKKKKKK ', 'KWWWWWKK', 'KKKKKWWK', '  KWWWK ', 'KKKKKWWK', 'KWWWWWKK', 'KKKKKKK '),
    ('        ', '  KKKKK ', ' KKWWWK ', 'KKWKWWK ', 'KWKKWWKK', 'KWWWWWWK', 'KKKKWWKK', '   KKKK '),
    ('        ', 'KKKKKKK ', 'KWWWWWK ', 'KWWKKKK ', 'KWWWWWKK', ' KKKKWWK', 'KWWWWWKK', 'KKKKKKK '),
    ('        ', ' KKKKKK ', 'KKWWWWK ', 'KWWKKKK ', 'KWWWWWKK', 'KWWKKWWK', 'KKWWWWKK', ' KKKKKK '),
    ('        ', 'KKKKKKKK', 'KWWWWWWK', 'KWWKKWWK', 'KKKKWWK ', '  KWWK  ', '  KWWK  ', '  KKKK  '),
    ('        ', ' KKKKKK ', 'KKWWWWKK', 'KWWKKWWK', ' KKWWKK ', 'KWWKKWWK', 'KKWWWWKK', ' KKKKKK '),
    ('        ', ' KKKKKK ', 'KKWWWWKK', 'KWWKKWWK', 'KKWWWWWK', ' KKKKWWK', 'KWWWWWKK', 'KKKKKKK '),
)
HUD_DIGITS=tuple(sprite(r,HUD_PALETTE) for r in HUD_DIGIT_ROWS)
HUD_BIG_DIGITS=tuple(pg.transform.scale(im,(8,14)) for im in HUD_DIGITS)
HUD_ART={k:sprite(v,HUD_PALETTE) for k,v in HUD_MASKS.items()}
# LUIGI lettering: match the reference's outlined chip font in green.
HUD_UPPER={
 'L':('10000','10000','10000','10000','11111'),
 'U':('10001','10001','10001','10001','01110'),
 'I':('11111','00100','00100','00100','11111'),
 'G':('01111','10000','10111','10001','01110'),
}
def hud_luigi():
    out=pg.Surface((40,8),pg.SRCALPHA)
    for i,ch in enumerate('LUIGI'):
        dots=[(i*8+x+1,y+1) for y,row in enumerate(HUD_UPPER[ch]) for x,v in enumerate(row) if v=='1']
        for x,y in dots:
            for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                out.set_at((x+dx,y+dy),(0,0,0,255))
        for x,y in dots:out.set_at((x,y),(72,220,66,255))
    return out
HUD_ART['LUIGI']=hud_luigi()
# Three-by-three indicator digits, painted programmatically.
TINY_DIGITS=(
 ('111','101','111'),('010','010','010'),('110','010','011'),
 ('110','010','110'),('101','111','001'),('011','010','110'),
 ('100','111','111'),('111','001','001'),('111','111','111'),('111','111','001'))
def hud_number(target,value,x,y,width,big=False):
    value=int(max(0,value))
    chars=f'{value:0{width}d}'[-width:]
    bank=HUD_BIG_DIGITS if big else HUD_DIGITS
    for i,ch in enumerate(chars):
        target.blit(bank[int(ch)],(x+i*8,y))
def micro_count(target,value,x):
    txt=f'{max(0,value)%100:02}'
    for n,ch in enumerate(txt):
        for y,row in enumerate(TINY_DIGITS[int(ch)]):
            for dx,bit in enumerate(row):
                if bit=='1':target.set_at((x+dx,48+n*5+y),(0,0,0))
                elif dx==1 and y==1:target.set_at((x+dx,48+n*5+y),(88,248,88))
def draw_beta_hud(target,p):
    target.blit(HUD_ART['LUIGI' if p.luigi else 'MARIO'],(16,24))
    target.blit(HUD_ART['LIVES_X'],(32,32))
    hud_number(target,p.lives,40,32,2)
    # Four reference coin icons, as a decorative badge strip.
    for i in range(4):target.blit(HUD_ART['COIN'],(64+8*i,24))
    target.blit(HUD_ART['STAR'],(80,32))
    target.blit(HUD_ART['STAR_X'],(88,32))
    hud_number(target,p.hud_stars,98,24,2,big=True)
    target.blit(HUD_ART['BOX'],(114,18))
    # Keep the center transparent until a power-up is equipped.
    if p.power:
        x,y=128,32
        if p.power==1:
            pg.draw.ellipse(target,(216,56,24),(x-7,y-7,14,9))
            pg.draw.ellipse(target,(248,248,248),(x-5,y-5,4,4))
            pg.draw.ellipse(target,(248,248,248),(x+2,y-5,4,4))
            pg.draw.rect(target,(248,216,112),(x-4,y+1,8,6))
            pg.draw.rect(target,(0,0,0),(x-2,y+2,1,2));pg.draw.rect(target,(0,0,0),(x+1,y+2,1,2))
        else:
            pg.draw.circle(target,(216,56,24),(x,y-3),6)
            pg.draw.circle(target,(248,216,112),(x,y-3),3)
            pg.draw.rect(target,(44,149,60),(x-1,y+3,3,5))
            pg.draw.ellipse(target,(64,194,69),(x-6,y+4,6,3))
    target.blit(HUD_ART['TIME'],(152,24))
    hud_number(target,p.time,152,32,3)
    hud_number(target,p.score,192,24,6)
    target.blit(HUD_ART['COIN'],(208,32))
    target.blit(HUD_ART['COIN_X'],(216,32))
    hud_number(target,p.coins,224,32,2)
    for x,k,v in ((16,'MICRO_STAR',p.hud_stars),(32,'MICRO_M',p.hud_powerups),(48,'MICRO_D',p.hud_deaths)):
        micro_count(target,v,x+3)
        target.blit(HUD_ART[k],(x,56))

HUD_STYLE='maker'
MAKER_FONT=pg.font.Font(None,15)
def maker_panel(target,x,y,w,h):
    panel=pg.Surface((w,h),pg.SRCALPHA)
    pg.draw.rect(panel,(15,22,38,200),(0,0,w,h),border_radius=5)
    pg.draw.rect(panel,(255,220,98,225),(0,0,w,h),1,border_radius=5)
    target.blit(panel,(x,y))
def maker_text(target,value,x,y,color=(255,255,243)):
    target.blit(MAKER_FONT.render(str(value),True,color),(x,y))
def draw_maker_hud(target,p):
    # Compact unobtrusive maker-style counters and clock with no asset files.
    maker_panel(target,4,4,69,18)
    head=luigi if p.luigi else mario
    target.blit(pg.transform.scale(head,(14,14)),(6,6))
    maker_text(target,'x'+str(max(0,p.lives)),21,7)
    target.blit(HUD_ART['COIN'],(37,9))
    maker_text(target,f'x{p.coins:02d}',46,7,(255,232,110))
    maker_panel(target,79,4,98,18)
    maker_text(target,f'{p.world}-{p.stage}',84,7,(255,225,100))
    maker_text(target,f'{p.score:06d}'[-6:],112,7)
    maker_panel(target,183,4,69,18)
    pg.draw.circle(target,(250,237,177),(194,13),6,2)
    pg.draw.line(target,(250,237,177),(194,13),(194,9),1)
    pg.draw.line(target,(250,237,177),(194,13),(198,13),1)
    maker_text(target,f'{max(0,p.time):03d}',206,7,(255,237,112) if p.time>=100 else (255,112,91))
    if p.power or p.star:
        maker_panel(target,4,25,58,16)
        if p.star:
            target.blit(HUD_ART['STAR'],(8,28));maker_text(target,str(math.ceil(p.star/60)),19,27)
        if p.power:maker_text(target,'FIRE' if p.power==2 else 'SUPER',29 if p.star else 9,27)
def draw_game_hud(target,p):
    if HUD_STYLE=='beta':draw_beta_hud(target,p)
    else:draw_maker_hud(target,p)

WORLD_THEMES=(
 ('overworld','underground','sky','castle'),
 ('overworld','water','sky','castle'),
 ('overworld','overworld','sky','castle'),
 ('overworld','underground','sky','castle'),
 ('overworld','overworld','sky','castle'),
 ('overworld','overworld','sky','castle'),
 ('overworld','water','sky','castle'),
 ('overworld','overworld','underground','castle'))
WORLD_PATTERNS=(
 (((69,2),(86,3),(153,2)),(16,40,78,96,112,130,168),(28,57,163)),
 (((36,2),(90,3),(145,3)),(14,48,68,103,125,160),(25,78,174)),
 (((42,3),(83,2),(138,3)),(18,53,72,98,119,155),(32,110,172)),
 (((55,3),(105,3),(151,2)),(12,33,68,88,126,164),(24,80,140)),
 (((39,3),(78,3),(132,3)),(17,50,64,96,115,157),(29,88,171)),
 (((46,3),(98,3),(148,3)),(13,32,62,81,120,165),(25,72,137)),
 (((38,3),(85,3),(143,3)),(15,52,69,104,122,162),(27,77,174)),
 (((49,3),(91,3),(155,3)),(19,34,65,110,128,170),(27,78,142)))

# SNES All-Stars-inspired procedural scenery and shaded tile artwork.
def _snes_backdrop(theme):
    im=pg.Surface((W,H))
    top,bottom={'overworld':((44,114,204),(180,224,250)), 'sky':((45,100,190),(224,241,255)), 'water':((16,58,133),(50,155,202)), 'castle':((24,20,39),(78,65,86)), 'underground':((15,23,47),(48,70,102))}[theme]
    for y in range(H):
        f=y/(H-1); pg.draw.line(im,tuple(round(a+(b-a)*f) for a,b in zip(top,bottom)),(0,y),(W,y))
    if theme in ('overworld','sky'):
        for x in range(-40,W,85):
            pg.draw.ellipse(im,(94,167,151),(x,110,120,150)); pg.draw.ellipse(im,(130,196,167),(x+8,120,96,140))
    elif theme in ('castle','underground'):
        for y in range(48,H,24):
            for x in range(-24,W,48): pg.draw.rect(im,top,(x+(y//24%2)*24,y,47,23),1)
    return im
BACKDROPS={k:_snes_backdrop(k) for k in BACKDROPS}
_snes_cache={}
_old_tiles=tile_art
def tile_art(k,theme):
    key=k,theme
    if key in _snes_cache:return _snes_cache[key]
    im=_old_tiles(k,theme).copy()
    if k=='ground' and theme in ('overworld','sky'):
        im.fill((153,85,39))
        for y in range(4,16):
            for x in range(16):
                v=int(14*math.sin(x*2+y*3)); im.set_at((x,y),(165+v,99+v,48+v))
        for x in range(16):
            h=4+int(2*abs(math.sin(x*math.pi/5)))
            pg.draw.line(im,(28,105,42),(x,0),(x,h));pg.draw.line(im,(104,205,62),(x,0),(x,h-2))
    else:
        pg.draw.line(im,(255,220,150) if theme in ('overworld','sky') else (115,160,185),(1,0),(14,0))
        pg.draw.line(im,(55,37,36),(0,15),(15,15))
    _snes_cache[key]=im
    return im

class Game:
    def __init__(self):
        self.score = 0
        self.coins = 0
        self.lives = 3
        self.hud_stars = self.hud_powerups = self.hud_deaths = 0
        self.world = 1
        self.stage = 1
        self.coop = False
        self.luigi = False
        self.partner = None
        self.reset()

    def reset(self):
        self.tiles = {}
        self.enemies = []
        self.items = []
        self.shots = []
        self.hazards = []
        self.x, self.y = 40.0, 192.0
        self.vx = self.vy = 0.0
        self.power = 0
        self.face = 1
        self.ground = False
        self.jump_chain = 0
        self.last_land = -100
        self.cam = 0.0
        self.time = START_TIME
        self.frame = 0
        self.inv = 0
        self.star = 0
        self.delay = 0
        self.state = 'play'
        self.goal = 198 * T
        self.level_w = LEVEL_W
        self.boss_hp = 5
        self.active_cams = [0.0]
        self.world_tick = True
        self.pipe_down = False

        self.theme = WORLD_THEMES[self.world-1][self.stage-1]
        # Authored SMB1-inspired course patterns, not original ROM maps.
        pits, groups, pipes = WORLD_PATTERNS[self.world-1]
        shift = (self.stage-1)*3
        for x in range(LEVEL_W):
            if self.theme in ('castle','water') or not any(start+shift <= x < start+shift+width for start,width in pits):
                for y in (13,14): self.tiles[x,y]='ground'
        for i,start in enumerate(groups):
            x=start+shift
            y=10 if i%3 else 9
            for j in range(3+(i+self.stage)%3):
                self.tiles[x+j,y]='M' if j==1 and i%3==0 else '?' if j==2 else 'brick'
            if self.theme=='water':
                self.enemies.append([x*16.,float(y*16-20),-.8,0.,True,'fish'])
            else:
                self.enemies.append([(x+6)*16.,208.,-ENEMY_SPEED,0.,True,'koopa' if (i+self.world)%3==0 else 'goomba'])
        if self.theme not in ('water','castle','sky'):
            for x in pipes:
                for j in range(2): self.tiles[x+j,12]='pipeL' if j==0 else 'pipeR'
        if self.theme=='sky':
            for x in range(30,175,24):
                for j in range(5): self.tiles[x+j,10]='step'
        if self.theme=='castle':
            self.hazards.extend((x*16,195) for x in range(25,180,max(15,32-self.world)))
            self.enemies.append([190*16.,208.,-.4,0.,True,'bowser'])
        elif self.theme!='water':
            for i in range(8):
                for j in range(i+1): self.tiles[181+i,12-j]='step'

    def restart(self):
        self.score = 0
        self.coins = 0
        self.lives = 3
        self.hud_stars = self.hud_powerups = self.hud_deaths = 0
        self.world = 1
        self.stage = 1
        self.reset()

    def advance(self):
        if self.stage == 4:
            if self.world == 8:
                self.restart()
                return
            self.world += 1
            self.stage = 1
        else:
            self.stage += 1
        power = self.power
        self.lives = max(1, self.lives)
        self.reset()
        self.power = power
        if power:
            self.y -= 15

    def respawn(self):
        p = self.partner if self.coop else None
        if p and p.state not in ('play', 'win'):
            p = None
        self.state = 'play'
        if self.time <= 1:
            self.time = START_TIME
        self.x = (p.x - 24) if p else 40.0
        self.y = (p.y - 40) if p else 192.0
        self.vx = self.vy = 0.0
        self.power = 0
        self.inv = INV_FRAMES
        self.ground = False
        if p:
            self.cam = p.cam
            # Never drop in over a pit or inside a block.
            while self.x > 40.0:
                b = self.box()
                cols = (b.left // T, (b.right - 1) // T)
                if (all((c, 13) in self.tiles for c in cols)
                        and not any(b.colliderect(q) for _, _, q in self.solids(b))):
                    break
                self.x -= 4
            else:
                self.x, self.y = 40.0, 192.0

    def box(self):
        return pg.Rect(round(self.x), round(self.y), 12, 30 if self.power else 15)

    def solids(self, r):
        return [(x, y, pg.Rect(x * T, y * T, T, T))
                for x in range(r.left // T, r.right // T + 1)
                for y in range(r.top // T, r.bottom // T + 1) if (x, y) in self.tiles]

    def coin(self):
        self.coins += 1
        self.score += 200
        sound('coin')
        if self.coins >= 100:
            self.coins -= 100
            self.lives += 1

    def bump(self, x, y):
        k = self.tiles.get((x, y))
        if k == '?':
            self.coin()
            self.tiles[x, y] = 'used'
        elif k == 'M':
            self.items.append([x * 16.0, y * 16.0 - 16, 1.0, 0.0,
                               'flower' if self.power else 'mushroom'])
            self.tiles[x, y] = 'used'
        elif k in ('star', 'life'):
            self.items.append([x * 16.0, y * 16.0 - 16, 1.0, 0.0, k])
            self.tiles[x, y] = 'used'
        elif k == 'brick' and self.power:
            del self.tiles[x, y]
            self.score += 50

    def die(self):
        self.hud_deaths += 1
        self.lives -= 1
        sound('die')
        self.state = 'dead'
        self.delay = 90
        self.vx = self.vy = 0.0

    def pipe_mouths(self):
        return sorted((x,y) for (x,y),k in self.tiles.items()
                      if k=='pipeL' and self.tiles.get((x+1,y))=='pipeR'
                      and (x,y-1) not in self.tiles and (x+1,y-1) not in self.tiles)

    def try_pipe_warp(self):
        # Forward-only paired mouths keep the side-scrolling camera consistent.
        if not self.ground or self.theme=='water':return False
        r=self.box(); mouths=self.pipe_mouths()
        for x,y in mouths:
            if abs(r.centerx-(x+1)*T)>6 or abs(r.bottom-y*T)>1:continue
            for dx,dy in mouths:
                if dx<=x+1:continue
                dest=pg.Rect((dx+1)*T-r.width//2,dy*T-r.height,r.width,r.height)
                if any(dest.colliderect(b) for _,_,b in self.solids(dest)):continue
                self.x,self.y=float(dest.x),float(dest.y)
                self.vx=self.vy=0.0
                self.cam=max(0.,min(self.level_w*T-W,self.x-110))
                self.inv=max(self.inv,30)
                sound('grow')
                return True
        return False

    def update(self, keys, jump, fire):
        if self.state != 'play':
            if self.state == 'dead':
                self.delay -= 1
                if self.delay <= 0:
                    if self.coop:
                        if self.lives <= 0:
                            self.state = 'out'
                        else:
                            self.respawn()
                    elif self.lives <= 0:
                        self.restart()
                    else:
                        self.reset()
            return

        self.frame += 1
        self.star = max(0, self.star - 1)
        self.inv = max(0, self.inv - 1)
        if self.frame % TIME_TICK == 0:
            self.time -= 1
        if self.time <= 0:
            self.die()
            return

        down=bool(keys[pg.K_DOWN])
        pressed=down and not self.pipe_down
        self.pipe_down=down
        if pressed and self.try_pipe_warp():return

        d = int(keys[pg.K_RIGHT]) - int(keys[pg.K_LEFT])
        run = keys[pg.K_x] or keys[pg.K_LSHIFT]
        limit = RUN_MAX if run else WALK_MAX
        if d:
            self.face = d
            if self.vx * d < 0:
                self.vx += d * SKID_DECEL
            else:
                self.vx += d * (RUN_ACCEL if run else WALK_ACCEL)
            self.vx = max(-limit, min(limit, self.vx))
        else:
            self.vx *= 0.86 if self.ground else 0.98
            if abs(self.vx) < 0.05:
                self.vx = 0.0

        if jump:
            if self.ground:
                self.jump_chain = (self.jump_chain % 3 + 1) if self.frame - self.last_land < 20 and abs(self.vx) > 1.2 else 1
                self.vy = JUMP_V - (self.jump_chain - 1) * 0.65
                self.ground = False
                sound('jump')
            elif self.theme == 'water':
                self.vy = SWIM_V
                sound('jump')
        if not (keys[pg.K_z] or keys[pg.K_SPACE] or keys[pg.K_UP]) and self.vy < JUMP_CUT:
            self.vy = JUMP_CUT
        if self.theme == 'water' and self.vy < SWIM_V - 0.4:
            self.vy = SWIM_V - 0.4

        if fire and self.power == 2 and len(self.shots) < 2:
            self.shots.append([self.x + (12 if self.face > 0 else -5), self.y + 12, self.face * 4.0, 0.0])
            sound('fire')

        if not self.ground and keys[pg.K_DOWN] and self.theme != "water":
            self.vy = MAX_FALL
        was_ground = self.ground
        self.x += self.vx
        r = self.box()
        for x, y, b in self.solids(r):
            if r.colliderect(b):
                if self.vx > 0:
                    self.x = b.left - r.width
                elif self.vx < 0:
                    self.x = b.right
                self.vx = 0.0
                r = self.box()

        self.x = max(0 if self.coop else self.cam, self.x)
        self.x = min(self.level_w * T - 12, self.x)
        self.vy = min(MAX_FALL, self.vy + (GRAVITY_WATER if self.theme == 'water' else GRAVITY))
        self.y += self.vy
        r = self.box()
        self.ground = False
        for x, y, b in self.solids(r):
            if r.colliderect(b):
                if self.vy > 0:
                    self.y = b.top - r.height
                    self.ground = True
                elif self.vy < 0:
                    self.y = b.bottom
                    self.bump(x, y)
                self.vy = 0.0
                r = self.box()
        if not self.ground and self.vy >= 0:
            # Sub-pixel gravity rounds away for a frame; feet are still touching.
            feet = r.move(0, 1)
            if any(feet.colliderect(b) for _, _, b in self.solids(feet)):
                self.y = float(r.y)
                self.vy = 0.0
                self.ground = True
        if self.ground and not was_ground:
            self.last_land = self.frame
        if self.theme == 'water' and self.y < 0:
            self.y = 0.0
            self.vy = max(0.0, self.vy)
        if self.y > H + 20:
            self.die()
            return

        self.cam = max(0 if self.coop else self.cam,
                       min(self.level_w * T - W, self.x - 110))
        if not self.coop:
            self.active_cams = [self.cam]
        cams = self.active_cams

        for e in self.enemies:
            if not e[4] or not any(c - 32 < e[0] < c + W + 32 for c in cams):
                continue
            if self.world_tick:
                e[0] += e[2]
                er = pg.Rect(e[0], e[1] - 13, 16, 13)
                if any(er.colliderect(b) for _, _, b in self.solids(er)):
                    e[0] -= e[2]
                    e[2] *= -1
                e[3] = 0 if e[5] == 'fish' else min(6, e[3] + 0.25)
                e[1] += e[3]
                er = pg.Rect(e[0], e[1] - 13, 16, 13)
                for _, _, b in self.solids(er):
                    if er.colliderect(b) and e[3] > 0:
                        e[1] = b.top
                        e[3] = 0
                if e[1] > H + 24:
                    e[4] = False
            else:
                er = pg.Rect(e[0], e[1] - 13, 16, 13)

            if e[5] == 'shell' and e[2] != 0:
                for o in self.enemies:
                    if o is e or not o[4] or o[5] == 'bowser':
                        continue
                    if er.colliderect(pg.Rect(o[0], o[1] - 13, 16, 13)):
                        o[4] = False
                        self.score += 100
                        sound('stomp')

            if not e[4]:
                continue
            if self.box().colliderect(er):
                if self.star:
                    e[4] = False
                    self.score += 100
                    sound('stomp')
                elif e[5] == 'koopa' and self.vy > 0 and self.box().bottom < er.top + 10:
                    e[5] = 'shell'
                    e[2] = 0.0
                    self.y = float(er.top - self.box().height)
                    self.vy = STOMP_BOUNCE
                    self.score += 100
                    sound('stomp')
                elif e[5] == 'shell' and e[2] == 0:
                    if self.vy > 0 and self.box().bottom < er.top + 10:
                        self.y = float(er.top - self.box().height)
                        self.vy = STOMP_BOUNCE
                    else:
                        e[2] = SHELL_SPEED if er.centerx >= self.box().centerx else -SHELL_SPEED
                    sound('stomp')
                elif e[5] == 'shell' and e[2] != 0 and self.vy > 0 and self.box().bottom < er.top + 10:
                    # A stomp stops a sliding shell; keep it alive for later kicks.
                    e[2] = 0.0
                    self.y = float(er.top - self.box().height)
                    self.vy = STOMP_BOUNCE
                    self.score += 100
                    sound('stomp')
                elif e[5] != 'bowser' and self.vy > 0 and self.box().bottom < er.top + 10:
                    e[4] = False
                    self.vy = STOMP_BOUNCE
                    self.score += 100
                    sound('stomp')
                elif e[5] == 'shell' and (er.centerx - self.box().centerx) * e[2] >= 0:
                    pass  # sliding away from the player who kicked it
                elif not self.inv:
                    if self.power:
                        self.power = 0
                        self.y += 15
                        self.inv = INV_FRAMES
                    else:
                        self.die()
                        return

        for i in self.items[:]:
            if i[4] in ('mushroom', 'star') and self.world_tick:
                i[0] += i[2]
                ir = pg.Rect(i[0], i[1], 16, 16)
                if any(ir.colliderect(b) for _, _, b in self.solids(ir)):
                    i[0] -= i[2]
                    i[2] *= -1
                i[3] = min(6, i[3] + 0.25)
                i[1] += i[3]
                ir = pg.Rect(i[0], i[1], 16, 16)
                for _, _, b in self.solids(ir):
                    if ir.colliderect(b) and i[3] > 0:
                        i[1] = b.top - 16
                        i[3] = -3.0 if i[4] == 'star' else 0.0
            if self.box().colliderect(pg.Rect(i[0], i[1], 16, 16)):
                if i[4] == 'star':
                    self.hud_stars += 1
                    self.star = 600
                elif i[4] == 'life':
                    self.lives += 1
                else:
                    self.hud_powerups += 1
                    if not self.power:
                        self.y -= 15
                    self.power = 2 if i[4] == 'flower' else max(1, self.power)
                    self.score += 1000
                self.items.remove(i)
                sound('grow')
                continue
            if i[1] > H + 24:
                self.items.remove(i)

        for b in self.shots[:]:
            b[0] += b[2]
            br = pg.Rect(b[0], b[1], 5, 5)
            if any(br.colliderect(q) for _, _, q in self.solids(br)):
                self.shots.remove(b)
                continue
            b[3] += 0.25
            b[1] += b[3]
            br = pg.Rect(b[0], b[1], 5, 5)
            if any(br.colliderect(q) for _, _, q in self.solids(br)):
                b[1] -= b[3]
                b[3] = -3.0
            hit = False
            for e in self.enemies:
                if e[4] and br.colliderect(pg.Rect(e[0], e[1] - 13, 16, 13)):
                    if e[5] == 'bowser':
                        self.boss_hp -= 1
                        e[4] = self.boss_hp > 0
                    else:
                        e[4] = False
                    self.score += 100
                    hit = True
                    break
            if hit or not any(c - 16 < b[0] < c + W + 16 for c in cams) or b[1] > H:
                self.shots.remove(b)

        for hx, hy in self.hazards:
            for j in range(1, 5):
                ang = self.frame * 0.035
                px = hx + math.cos(ang) * j * 8
                py = hy + math.sin(ang) * j * 8
                if not self.star and not self.inv and self.box().colliderect(pg.Rect(px - 4, py - 4, 8, 8)):
                    if self.power:
                        self.power = 0
                        self.y += 15
                        self.inv = INV_FRAMES
                    else:
                        self.die()
                        return

        if self.x >= self.goal:
            self.state = 'win'
            self.score += self.time * 50
            sound('win')

    def draw(self, camera=None):
        s.blit(BACKDROPS[self.theme],(0,0))
        c=int(self.cam) if camera is None else camera.pixel_origin()
        if self.theme in ('overworld','sky'):
            for x in range(-96,W+96,144):
                a=x-c%144
                if self.theme=='overworld':
                    s.blit(SHEET['bush'],(a,192))
                s.blit(SHEET['cloud'],(a,54))
        for x in range(max(0,c//T),min(self.level_w,(c+W)//T+2)):
            for y in range(15):
                k=self.tiles.get((x,y))
                if k is not None:s.blit(tile_art(k,self.theme),(x*T-c,y*T))

        for e in self.enemies:
            if not e[4]:
                continue
            a = int(e[0]) - c
            b = int(e[1]) - 13
            if e[5] == 'goomba':
                draw_flash_goomba(s,a,b,self.frame,e[2],self.theme)
            elif e[5] in ('koopa','shell'):
                s.blit(pg.transform.flip(koopa if e[5]=='koopa' else shell,e[2]>0,False),(a,b))
            elif e[5] == 'fish':
                s.blit(pg.transform.flip(flash_fish,e[2]>0,False),(a,b))
            else:
                s.blit(pg.transform.flip(flash_boss,e[2]>0,False),(a-5,b-11))

        for hx, hy in self.hazards:
            for j in range(1, 5):
                ang = self.frame * 0.035
                px = hx + math.cos(ang) * j * 8
                py = hy + math.sin(ang) * j * 8
                pg.draw.circle(s, (255, 100, 0), (int(px) - c, int(py)), 4)

        for x, y, _, __, k in self.items:
            a = int(x) - c
            b = int(y)
            s.blit(FLASH_OBJECTS.get(k,FLASH_OBJECTS['life']),(a,b))

        for x, y, _, __ in self.shots:
            pg.draw.circle(s, (255, 100, 0), (int(x) - c, int(y)), 3)

        a = self.goal - c
        rect((230, 255, 220), (a + 6, 48, 2, 160))
        pg.draw.circle(s, (0, 168, 0), (a + 7, 47), 4)
        pg.draw.polygon(s, (255, 255, 255), [(a + 6, 54), (a - 15, 54), (a + 6, 68)])
        a += 50
        rect((175, 68, 12), (a, 160, 48, 48))
        rect((175, 68, 12), (a + 12, 144, 24, 16))
        rect((0, 0, 0), (a + 18, 184, 12, 24))

        if not self.inv or self.inv // 4 % 2 == 0:
            s.blit(player_art(self),(int(self.x)-c-2,int(self.y)))
        if self.partner and self.partner.state not in ('dead','out'):
            s.blit(player_art(self.partner),(int(self.partner.x)-c-2,int(self.partner.y)))

        draw_game_hud(s,self)
        if self.state == 'win':
            txt('GAME CLEAR!  ENTER TO RESTART' if (self.world, self.stage) == (8, 4)
                else 'COURSE CLEAR!  ENTER TO CONTINUE', 30, 105)
        elif self.state == 'dead':
            txt(f'LIVES x {self.lives}', 100, 105)
        elif self.state == 'out':
            txt('OUT - PARTNER CAN CONTINUE', 35, 105)

menu_index = 0
menu_options = ("START GAME", "MARIO & LUIGI", "YOU VS. BOO", "LEVEL EDITOR", "WORLD SELECT", "HOW TO PLAY", "EXIT")
menu_page = "home"
selected_world = 1
selected_stage = 1


# User-supplied logo, embedded RGBA pixels; no runtime asset files.
import base64, zlib
_MENU_LOGO_DATA = (
    'c-riJ2UrzbmM-_+?&-NR(|zYAC7eXgIp+*Yk|1IZV9tnH5wn<c1aromvtq^^!JI)56j4+p{_o#)4ochM^_y>A-|m@vK9^OeYS-'
    'Rtt-byg>g+1Cw0@aSe0=;jzG-Q{5fmSv^^MlApI<-!-'
    '|g*~WN%u)SN|JiPD@Ms`p+Ev`d4fC_4D_zx3B&e*qiVxV(Sv0lH}PgZGnHsG4q^Trgm40j$g6%>*v4M-'
    'm=uWl4JbPR{mY4EcWg+ZvKDT$0{41`=9DpY~x2Juity--TAyHxNz$kR_;1oVHY!`vp9$UB{BWi&)>n`p!VC&N$DNdAHMYZ>Vsljy'
    '7L^9*B#9>3r}hJKhEBWuPpkGuPD*9wMWt~-'
    'FjRD)YehPDnS)h)#x)VE8nBdnDnU0+kf96kNg#LzkdEp_9ppsS^T#{S7c8*b36aNFt&PoD|q=1etj0@M<y?rA=#K3YhV2{+newg4'
    'Fvdh!IqP!g}~MPS5;GslJ^z3Ush39{N`O%-lHO{-'
    'F;@MjQaUny69J!{rdSY*c;783S{5<%I0i3aaY*ehsx@js_Gg%ds~5L<rTG89u?y9!xtF3cvq%Wv;7m>+NYRo9c%ChkFJKjr>vTF='
    'UGYRo64G+qfg6FT2YPax;o?(mE(0qrQ~v!Z8=i;Z$E`Ne*eAWcUl(l|ANoH=GV`!pTF&Xhe5nTOPQb=v|!Jo=da4~{9R?uy1Qj4`'
    'B06j+FBedC>N&2oC<ZTj$D8Ay<=B}1#L~MNuS>}yjAkg@R9DH@)I*)R&b|LOWr3>Ut4wid8rh<uN1#U(fdkBz|#CzU0o~5e&zlP4'
    '4AhowfmTb8`=$-Ia=z=*Y`KSV(r(@U%lU<`EAI(-AMa{AqxxJjam8r%EJ=L-'
    'mVqD$D=nNQKv~BYgw|0TuRv6@w~!1zvM+TBKpor5A8WEJ&mETYuClU{im=uO&km8IL3SZft>gF{Ha4-'
    'tp;2q3SQ0Hth%ZSHP!Srl~p`li(O~(aIfGcM$BFhEtBYG()}VwN6Ien_9bckg=1P@?EkrTe+y~-l`;O>SpVJhm-'
    'y29JM!>f;rY+Wp!GM%qV+e-'
    'o%)>GHuy1#_nNk9e^HGZL&Q@Js%T$ooBM2n_5at^s`saDI)MXcb1`W47HH{2hcvX|f8dXl>MDIZyR}Wtcu=L5rIw$%I^j_2Ay!)_'
    'Vd}4Z>hhkvs+qQO-;3zp6I+Rd;A>6ZT~A;A6VWfl^VffY{@S^Q=l?s#`di2RFVR<O3QSq%Ja*NwryAR-'
    '`2;A`$1t_62^*|ya7KKuRUfF^eI~EE^Z3<|+Yg)9O^xG!Sgd`ej^Xj&3|+MQ;q}Li+qKm-YI#1(C}FHl4Y)DsvoUbwL<}1}MWVr}'
    '6ETD|XykZ|95bnINLo66GV?0e`knS9t#5TFb327J`4fGsozCM8Nc%I1Ykt>AP=oKE=#SfeEBcq{%kPu^N}K-'
    '+HPTQ$KaD<*|LJ^vzl|nI-+$Lgy<gw9;duZ4w~kw{7tx=#n$&$aAniZ>{<)1tw~f-'
    'j;PbN{ztqF;{@iihKjrOr4ch)GP1O2rJvI7F4d+ZE(XWi8H(Bf7<x|DE|1|S^*n7xWVLLU0Q`2cn(=cM(4D=s10p~B@P=l|g=8wZ'
    '#-'
    '6zA;*dyvhi=GqLK<oRU?=;ETSO1_m6ZFlPWe1i#D=L*FDSY?wb0E|B5b+s2cmxIoSz|(k9VSHCV|<h&rZsm)OA9%Yz0EK+&Kc>^4'
    't0y#c_A|~5KEH;1z~CDAoVt>!7<JLvQNhvwAD~%lAvITmUb2tf~8$T)Z5PW#~QT%M8TiVOV=g^{Yl?TyYO6>hSvlkqhTLOpD81${'
    '#>v`8Jf1@xVn8q83LvLm$BV4j`2tQCe_nton*3o!?7ev<T;@~Qf57M3jEaePvrUZJ@E5B$B}sWg4BF`*8ive69Y8;Ye+M`#6u^Z>'
    '*SBjj{cf`HD!E3(sA~a!D}SyL>(p8Q?Nu!ItF4<dw(o!?T&ESk99+WtdQQ^4dbI-FfrB*Q(_#@KRyB{&t8&juISxIRMu!>T0^RZl'
    'y7C<DX!``df6~mD!=^)&mF(g+#~&$Zey39d{F$h?!cqcn&)pn)ZHw3hr6X8BzZ@rO~BMxXFM6`iJW$JxSVK@TiqS-'
    'w4W0)f=qEZ!4~=bTyeL%6LLG-'
    ')#Y`zt!_xUq?<{CY}C}*raCw23rZB*2JI5nZN;(NFZ<J6qwdSP`bLtqrf+f1u0cPxnq#65&A1Kdrr_&K(u`l<zWzAnQg6F_-dDG`'
    '`9z<2wX4qK{w>YEXrEip$0y#^-'
    '}4&Cm)qI)Gw+GEk`8hcZNJcgoqF5lGu88*+xheOx1@7otEN1O>f3zgwSLT8jf|51B%c3tE*j2By)N@U>7=2K>vg6%*G1jebzXa=l'
    'XdmgB%9h9-'
    'lljmH33gkJaD_K19IBf;#!g;HizgU#?=uy*YdFANd?|~tgcTQ)%m0Vod#!JrfmACWfcGOAKkzF$Gs6ELG1_o1oJLwi{BN$|A@U$%'
    'CO`{ac$<6g1Tb`@8A&>h2uSaaJsDxo^I%X!@aC9$FVU^#>g<%UJrc?b&zJEgV9#HNVU+#NOK*GFw<6VH8h+wj5L%q#8jKq7(>l?j'
    'QhjQ8e^o?UR%8-jnL3=wj06o!!-L6H8?M>8DU;OmT03bjVIa<)zENp-hyPQ!>tZdHQSMz>%@7%!*HpsnqTRB1Cquw*Vf3Pt>(d8`'
    ';&YlHIyod=SDTyAK8G<;SEUAi<!2D)clV$6}o7wmfcJ(PrbZiJ4_@0uutQ&t;HYn@`)cYu7%F$c@WoFsOLgWx@vhjXKH!W`}Mj>6'
    '}qa|f#qji2;PTTh`H2O>q3leA=+z8x|Q^+q2X*dgy#pbZ$ZN}`X6GWj~k;Ru{Tr?8)B?cxUn79wJ^c903~85bN^L`Yd1Wqs@-'
    'zCRJz}Nqxc=J7Qe6k6w!d{r^RLHI(FqzEiI#eihKO^z96#ql#ZiU94w!=<4i@#hZ@{``5wz}6xDczM%V4>?157Wrno!Z6>B2(G2c'
    '~&Q_WQvWvhoY8wHm78e+Dq62q+(*cf7rwSfj$?xVy~Z#89ltB^rj?5V&aFMTZW(Z_I08K%1EV{MQzmht;iFXbna+Iy+6)Xxx$c`n'
    '6N53@YkXP^<5@ca@_CC{^+L~QG+;&ByL_#0rFlL7<H<;d_gkj7c!Mg9aYJ}POOL4GoP^|6XPj<uB|%~px!0S3tQRY`57^Bg~uZ3Q'
    'h6G6Wc60gok{$uN)GrT+TlQ9-^x%P2_jw9L-'
    '{bEu0U%&C`>p9~*$zh9EjMTU<7R&wl7)^bd7Qet(Wp(OhfPx8<6OEk3DgL)$^^*6+1M+HV$$+0@f5UY6YQt}~<uhB<_L@KNfFv4U'
    '91yVUDYuK;QjdV`P=B3tehPOWX;B}n8CFDiuZI+t>`&Q4%GWNTS{4Xahljelib57<`-~Bl!3%w1n%-'
    '={lx3mF?z8A6IMcfy2HjaFZbx<NJ)JT$dn5_yI1_U5GN`>{!%y56YH!?$%SnsDqoRtDovX0_4L)n^JuWMJ`DyunN_@P#yjA<lu$y'
    'yYaeZa((2VX?>o)IK&vHX*)$&%Kyh`?snX1tC^n_=FQR_)8X_NcJtMR^tcgTt|{odZt9a^7rpu#`4%HdcWd&WvYva%^v^!ikPfSQ'
    'Df|nv*_m_VYk?J9`{#ro{2)`ZyM=kE3x0+#2ApIM&V<Cp*|<lD!VLCOG28z##06Ho?&-'
    '1&&6ma9mJ~K8{4naVpUX`x7jYW~q%+jHwrUd0|Hrju)+z+GWS6cn#Y|DLIBQPIh+1DnA*fc^V-'
    '%*$ao;+Vh+O$Hn+;dxUKdMRJ@3Go0*XhuO|L^rv>XKg<^g;w{-$j-ygL6%LaQah!wV`Xm?ZB#)!*<+#|-'
    '3+H>d<6tEDh*9Dg+Z}7BlD3B<mE_qG8$<Om&cy&XlRa^~lLPjKDJ7n>1<#^A`8XV*z_B(qIMmt><7{-'
    'WDb5O)`*>kfQzIOTkmInBiTV;U3K@<zH^Rv-'
    '?pWX<!wer|+#c*JU3(}(Ch6^%hK}%>Bh>Yo&Mw5JE@lRpQ$By}V}8FsT&;_v)bFtv&75$Y6Xbb+OKaj?7ulWNkki8ryTkNxGL~}@'
    'E840_@Nu@gD|W}3VuGU_*HZj&x|;{~G*wFNgnsMk5c@sW(j2F|IAflh9#%zI;r?JB9B5&M6+UuIAnx{1FGs2KbO$~9M?LK0_b_t>'
    '{Mrq<J3Z^vgNH@0QTXN~MC{7kdE(jP9jD4?u0Q(1qwCDefr(@7|7eZHKhLKjzh6fUoR`*m{Dw1n#ty|ty1L<FOT)U8(Q=$2#^$*x'
    'FrIN>f4CCo<CWM=J#TNK#B?uX+)MUAR)8GmTIl0S8v|T!ZG<a=S{dSc8$-'
    '^W0dXY!upGw|U2#0Y0((N`xSU{sbIrwE(pDmcP164bDX}F~i7A|iGrfIjzlPY%zE4QDr^4wted)SO3HmtAYqt}FV$N5Gb58rYU=M'
    'k^-iBkh6m1M}QSj7KU`@rC%UI>1hi$D~aiOz4*7?YAB2I-'
    'I#%a;+0_i;ay~Osr*r&kV0$(FMP7UPs`pDtf*ITi_1i^!vt|X|4DHV27o_PVLxW}4yg}1JxpW_YiD6n=Zo<4#y>|^^GE^-'
    '{{<b)Fm%$)*dk~|k$sOZmVht$LAI3;;fVZYFGhyp9ZtnrAo&GrC2sqOiAb)Sct37oOd2qo6~%NYxGu_%oB{vc1bm5DjT)z*gU`H<'
    '$s2-'
    'n*hN%HJ$s*mxEmB+ifQ#UGX2~<cJ7x)qSyUc5EaQ==&a{ihz4l)Kl9TkKF;rvcqU1>%ACK!GqG2g<st?;M4xa(nEyc5nQI$$|@%B'
    'Fu3SWB~!V{52_^3i8epVwOI*M?i^Lrd#leY$o{`?pS`GWT>z-*~Fku!XDsAanb{vf1EJ>zLtgf3lA0pK$$E{W{0`&mX?m-'
    '8?<Wg1MoxCc{VMH*yTOQc7_pr@0by1N1S-'
    'UWQ)Gy~7nU4EHfbZ!2x|p>OOb$VLzSNdp8i&m3sSHteH?QU|@9%rM+dg}#=J(M!~Bwz`r%9wN@vSR<Bb_cNSiIM>e~XImKI2;;y('
    '+R-`A&2rA6xGvdRM;dD|>&337I%r|U*h-'
    '&2&|W=$Uu)KpR(foshn^OCNOzYbw;gjdPZ_qgcEgPx4(wM?!qNohM!l`n{q^Ox52?S6F8Y(VXt@j{{H&yLl7(zmpQ*nf@{z)Jy(}'
    '6dQmLeE+2KN*oH0=;`Gv!zV**<dDvWkhVgU6tkU2tV;~&w1HOoNybaAcFhtS~+9|cY{V}2T}!T^prl=5_;eDTHxNb@sCAIAA!tc#'
    'KzWLOodlH#8jL*xy@XKWy5M|)dfYNQ=ftl7?1=t7q=>8j_)Mo-'
    'e+AZG<OMHykXivlN^H=J!r?6IFy^oiRT*Lqs$Nb;s|?glx?sSg>VIoGLy*3#VfrG9!_X~<eVMlbG<WWQHiiF{RttXA&0-'
    'Pe_RmPz@7@COS#m|t7cANYtIlm5|9RU2e(jBgs52YvN_UtjS*VcpSJVhxqR+|P}b+b4(EW3rQ~ri%e}YbC=5#uPCRXPH-cnHZp5*'
    'BFc%*&3q<$6;9iNKzQ7DTeo}r*MquAC8g95g0i@P$WhVYKBzqk4WaZ<S>jF5QhFqen{rLosCgQIoMI!=gAl~&Mx!|z^Qm6>}x7wD'
    '(B8q2T7s!7&<JP{Y7D9N)-'
    'EuLh8UMqz#Oe#v9JQhm(&Hf)_!3Ndv>tuU#M}c^P0!kOCVL+;ORkJ^R(8Pglam)C7YEMk94lEJmb6OMMPcR@11INcO`%$^VE?L>U'
    'HzOZ<-%loEzi(x~B47|`5}aa$(EF5w#l9d9OTI2o*MY%yv?OZFE@y)?z(-XR#=Hv&WZM^l%r(4t*9yj3#XV7}1YNE-oRK1dzboP5'
    'Nv|5yy^6OKW>Ly<Z(9M<lR=xr;*WyZV%)SJMWh?^oW3)0bntFIgN6o-'
    '`FVHngmk`#eKynZ0Rj~vwszL6p5#XN2~eaxvo0TRwc&aj=iL|Yd_4C)tzVSPh6Ph!5PW9oYJpeVI2cx+g5m}bty_?<MMDMk*7MBn'
    'ya7{OX~TaX;<6FiXD#}x;t=Yx!&2O`z{Euya*XraI;2iEHT2DO1^CeUhR5(q7PvO#eVL2ShuLC3C(e=9wY_CMq~nRqQNX&u^6#Mu'
    'Sf%+VO*nn9+z*dJ$(Gwm#~SLFK47yONtxVoVwP@6?noF|<m9VHzh9U>jnZ0qT;hK@9#W26J9yPk-_tf_jlPQJ)oNnlOXHPapSh%<'
    'kjVvTaDnaDZx5a()!b7$uAx)WdYceKI2X8bx0)$&-'
    '~UcAcbj^54f(MqL<z3n}4sha~1h3PRzRUyz)iMIz5HT`6N!Dl@k{$l@d1NjbWuHA$C2iu`zum$FN>q|MHs6PbG7J13h%+nmm9mRH'
    'MHFQEfULE@?osM0Tn<2zVfxH9-S{UnM@en`Y{R*}@MLMn-i~Ap!;oJfrv~yA-gSoJ%84ouTH7;{l`VGIvjIjw0K>jR^o=<4z>8$#'
    'D;S{7LdLYqSjtmdR&))vH-'
    'p+*aMjug}hjkf!)a`2bsd<xRrF?ZqzR>wGjlQxqHgF2%7kglMCs%Yblw)68cU<k^jNPF!31>nVhoX&et-'
    'B*Km{)F0a6@5=Yi*>30knR!2+)A2{`t<Y{z8uUKLKl!j6XD1?l_UslsGe~8AqRaAlewaql{T=$fddTqR-vf(-'
    '_r{7ohZHKfF5D9j{L(qwE~%Y+q7uiCzoJ(d_5cQ!gGT<@CX;lbun1ycyoo_6D@D$4KTv7h=^oo5_6Y>VN>;YG;h~e!6JkWrm#NlW'
    'BLmIaW{hA*c^tpXsCC*6*L`-GIbceep6o5fx|R@%-E%_G5@tA4^>AV8*;ohCQ5rUqfA7nGuevqAa{Rnn-'
    '!NQLgTq>wBr?_(Z)lGBl7!v^&=iB^;+NFBy4<x}hy|qPboQoT4lzL_A}z9mIU^X;u<GJl{guh5XcAb{D)l(HWIzI$?T@A)1)#<6b'
    'K{I@%auY>W)mcW2}Eg&}ykKaM<gm2_EpISshf6|IByk?Nwt^#l>im<LdIdz&f{BvYb;i!R=0r=k4zG?X5vOeebI)v5j{&mDu0M>-'
    '+VRU3(R<k3Zj)7?CoH<+NAwF+5F2hzOn;a%P=l%4Lz@p?)0`j4o$THiT+HPjDf=Le$nR9{pOXK!zgMN$)UjPSC+)%F&wUlo!c$QJ'
    'i&=%)`fw_wf29I2Hj9wmF!1{*4%^_@XOoPENWZ_=dB0e$A}@=8kI?iAI}w88!Iul}*>um2~0)HwTDx$`9Rpp$VXHN&kGm}n=*80O'
    'yNn5&QHzExvg>>6wXJe-0TS^lWHKMjS;9r1L&1<H2V;?-trly0#?>1IprleYXNvO>u=cT`+W!JFJv4DH~AR!Y_=j^Z~RU1a(jV-'
    'm+~;ckN5oT)(hJ{0eY#;Z*hc)7{)FH;u#*6fS6B^ymqxZW0(d81KyB^}+ut<c>>j>WDDOma}chcV>t(&qS>I~v8?!ccL&A0Ey$Lj'
    'F>7ly0}eOUm$aO9Rr#^>VX?hQx7>!?9j$_5p5<K;E_l#5l6%Gm~MViyVVl-'
    '!`$9p>RiMROF38;R*wMygLm~mwR&@3)Eihf;p`%;H=9S<D?6JJvqiQf5e?hc(KI~AFd5W@fLsFO;@07zYjj-'
    '4ac>NSR}a`Vw9}{)0lgYW$iW1P7h5LD)b64K<%YTcyqcP3KtvT-Sx>RTxNp&Wv-|@-2o|~#t1jm$2jsd-'
    'bsZ}a|PBf>J3z1$J_G*P`b@Qn!{I{%&A8;z1l3c781Q`AiL1Dm`g#$n_N(Nnb^BD42dD8Xu<qpCVfG=qXJVM<wz%=V_1ibG-o_(>'
    '4pb=U2B5`&i-8?;Y{R>nwtf`={<GB$YWO?Rz7_37WWHZW9r%?k4zKNRO$s6|NQan`=8~z1kSRVHws+kbalg(fuT6n(-'
    '#+6GkKdBVn>Q4^OE_vKR*Dk_q4{Pk+!&)YK?aXJ@IOr3tnv(<gB5F`_3rc<%ZIoE-2j-Ok10Z=W9Ih@p^xh-'
    '5HDaG0qqgXoG8mL$JA>C&FB<kb7nt@L~;0k9Nk#YyD8X(E}x$+1E}t;?xB%w>hh6tJu0|wmiSXmHT#heYhFk-'
    'I#(WnNFyAFbTz%($ON&4s+sMaI%Ldyp80@Tigs4HzwfrOkTeu1c$pA;PzZQyxH&0aoEoe9w+ZFx7TkqV+z?QPw^%jlx4R@`MH6}U'
    'ttS8or)V<k`U}*gp34FWOejIu(civwsl0+-'
    'Eqj9q>mT7THyR(E8L&!LTnDf+?J*Ywlu|qK>=v%Y=hCUy7Xn!QLr%*C3_N(JJ}g$*}i<g8_KVa0B(;!+aP01k8sAhUOqV1#T&UPf'
    'f&`)1)aTQz?G?Ze{}%zMq8kGdpxeBnd54@J8-%cy0b3pALxYJ1A`E2Yl01##8|}%ygt?n6_@+t&9U|<T5W^ZyWJ?KQv-'
    '5ru&>rZ=?*u}Ilu1-'
    '!TalJc)HLGRW}Bq<kn1dj`P5TCJwkUBm_Ch!8ku47`ekjq<j7=Vw`Zlw`*;nCZ0j_Y`>OqYlES)vo02wzOB-'
    '%cod67s@}Y>LW|*<rvv+EWPb11^*i-*{UYxDa&;TB;=d`_8S!t=mNb#!7;DQkt*`%9oPGDB-mc@xO{Ds4oQ*CncX7a#9xnWDfSd#'
    'q_!=m%Ybf*oqQ!W=!5916$Z=|b@h82%+2@J!!@hV+DsM<f{7`<#hZu9^yg1XoobYsgOI#RehF80NP?<XrulBV^TjmsV{0tFq&l-'
    'JEIBS>HDBa%_k7t>oWLGofO>{v%<EOxD***`vIp9t5lIX3p^^~Y|r!(!}5sxywIS%b?xH)}-'
    'Cu*O}$BTV~5X*Xh7RT{5)W)^>k*Iq*4UgtpU|$<0uBTg|bT{SM;Vku2e%PDj^J)8*+qc}Rap;7?)z*~91G#fUae0Ix%1=ZB1q*R8'
    'BO0-eDl7^zM5whco^5G|kGIF7c#Q>)_0Y$uUW`w>eSzx(FuSEWf*4!xw9!XvOMOgisQ@0&MCp-Oob08GQ~gbeYfqHz^}*|1%mePG'
    'Q?5va*(<Ou!Vozv3~;rz5eB;IqXThPcWDgXU+Ke`<BZe&OmVWeF?~)bs)?nJ?lKH=H$-'
    'nYBP<;xbbJOCxkHh^SRW4;dgIP4FWj1JLj5{(JmUHg<vmFK9`yc9)O$I%r8|V4?Qvt0E$%H2!kPXik{_*pG!5m)`lF+t3YksKaHW'
    'kA&UdoLoq^t%@1}>$C`a7s;UwYgca4mL>J9V{u1Ud*x1N*$R{XA_uBy5Uc_rm2c=xgP!Sj;ZThCsi*Q_nuK0Sc)3)OA)n0h=_+oE'
    'uZ+2Q}!c=jJZ=<GV$F9ZjojA};P%CR|EiB-M|>9=7~Yxo-~i8Fip>^XS7F90Q5iJP77^nE1Sz>D4CC?Xz8_B5nul<bXT-WSQa^JQ'
    'BX6s&W?iGBunyugw6?}73&%~7x_454N^80jd3pMegt$2#KUrCt(#i&i<}R3BsHO?Ob^X}>34Y!AlEolQugq!5(s2qpzd$IJHn5%V'
    '4>SnGtdDaLr5L7Um-g14vQ@L;x&)c<5p75t5KaAQ$3)X*+oZndQ?yAorrk}oeMz25JS7dxBc)!uN4Uha*cJP~-'
    'gkK3L8)B!QQ#|3xhTjO|d72~sr)t>lxz9lYBbY}m|=iKGY8?}+YwG%4uPR8raHuN>b=vLvEd{B3_A7(I~1?bCgJys71W(tf?AkH4'
    'nK-uwl=B3Qzb_tAmN*F8M?u4>K;rMvA4SGe|U@YsbqY*NkY9>QJ2L(F%D2TIBcz>xIUhlBuwO+)73*McIK+W+ENb-'
    '`SpOX@?9A|NNE8=`8O85Gql>FpQFu}z%L+YHlz-}kX7>wc_jH$aKB|lfPJ6fWbyPKhCdlY@7w=_onYFixaVu(949mu0A-'
    'kyx2iws62ZD@+85;-'
    'w)>}IXD+E0P`tRI&}GoJNystsX2p{4b$+Yhci%oRa>14k~{datUcrZ)FwdF{@Jr6{eaLQQQQ&O9#@FA<T}Vy!-'
    'z```!L_IgH5`usu5q}5Nq#F|GOOZ&~+EZdmMbDd^Y-'
    'RNIbb2X&T`|Zw74KeuFai;ePXX1B7aX(+sLDI<>ao<3RorCR&v)L#m&R&bSve!$(TIHn#<fOV|fsY>M1}GUX6qrej&hh8Ij}q%5R'
    'k$;kZ8@jHKFf%eGHyj~`Qc()Vy`)(EcGzSLxm6%Jscg+`14=}u`KdH50aZY@8modt@pywL{lsY<h+q)2goruNRCAz3hane;`!PTy'
    'g3vo;pNR<#yw*B)mBH8pNzzv=^hATjW*jy9|6WXxXHY+`cXPcw%8CO?h?LAnU}t0{C$%hhb+oH*H4ZazH&_SkzuyKoH191ZLO5Z-'
    '$YCwrab$-DG%+LW4&a~T6wVrPK|M-U(&-2PX)q=Gm$q6oRt!1WxKubnz8-$9xv2h?t>Z36#|K~+~zX0WW6-'
    'L1#$LZCiBsF>W98)w}{d7W#sGiE|H%*FxMT9$IC(x$vSJQw+iQC6&S*J)|oM+?&2tvU+65=%Vm`PHRDeC@o?0f=!nkV3JhkuHdZR'
    'k?_vhrpH9C0HRA~V(kJb4WxnE!{auVO-'
    '(P`+!73~k6r!eu!vBWpA#bib$_@llcXsqs_9))!fTE4Iczc3=X;lEC1kT9Y=@=FEN2sLV4>CRVusYTS&-'
    '%I6g>fEy+6|aEVcFj2)7Bl4)()3f*WlL6@;`a-'
    'QS+Q=&E2QPh#0tFciYsZOFNHQxnAZL|E=ad0e_FU_LUlE$9_}3#b$g>Uh;|R{Q0k|FNJS>zr`&^eP2X_dGQWd>74`d-'
    '~1`gWV?^`3ni}9@$68PzO?2@;7r_a^kLq(W1tQ2ggMQ=K>A7gfBIOFyMMgal{G-Hw4St=u>yUm!#>>hHkPA1{njW4B{qfWqU2aI-'
    'kpviHr4f7@n&0;pKVT`*bEWG*<=rWgwxhePxeFY!`aMB7-'
    'zOPaxR^u{qi$yaG;wlGKk@UX7tTQ^y7vyBy*f(jyKDl@i);3Z!Zjx?B*41pp-'
    'R4$p&+LxY8337e`4rp6zQW;p~RM*@KBF7WYtgh&obTi-?@`-Gy#g6={fG?7tu7>1QINOfpHH$*wv$)WZT5d4uWK-BBXyHe%-'
    'm<*B~YA1B6n!B<}!)9Z1zRp4w2ab`=qr#)}6m-5n@%e^o?!5D!CGTe+)prx4-6XFHVW)WvCnETmCxwha-'
    '#3hk?3(S>lwnydpj@UE664r7RZZZZAbycF1uM)KaXXg{~YLk_O%~u@j&Cw84N%2gL$F|n`Sk!~@?9m+h2KGn!U(y$qWLcr=T4&st'
    '6^=#TjiviI$tGeQshUz42m4bOLayB$^KDLV`jzJRa55YfXIbl>jzVo-JG@#OfTo<!bk>7voGH~f^AI?5Mt-szg7kH;@xX~MpFaEY'
    'G3!5mE{&i4mmlE#-F(d7bR1fS2?-'
    '6>i+uI>%o~fBSv$PRvb*pl7Qg&mA}#IHBefFF{_unDo^0amNHe3FF}CV>cHm2#rC76en8vy(5N{5K;N6*4tevA#^JFqEOo&3fL1Q'
    '>8RB)9m;3Sj7L02Yi?X_i??5m5nS7xB%T6dIZN1^;wEXocBvOegI{Ix9+W~z+|?gnVexjZ{H5Oq%$;T7|qw@1PydUL1=s-'
    'Mon&R!nyZu}D*b@kw>P{2#6l(w#7oS${Dl6G7DV6oKyn?nJtr$jF4i|U7y@GzqVf`~7HvmjGFDW26bK9?Qz$D1Reczd)7w@vUqrx'
    'h`jj-'
    '|wzk5UeIrHnG^Q5HQo%H?p=)yC$o_Nacon%Hm6oU{cg9%V<v+21sr7!v?rWg|@UP!ea2@qB9sR6U^Hw%U=OrW_}nwOll6uMWVBco'
    'PH}$dOB&wK7*?l89#y=b-'
    'FZ9QpRg+hY+Lq8^Tg@!BxFIot$Qw}+wdLK;T2uw%ScAenh%J8w~+rJ>^HAl6nvcqiH)3dV;EZBczP35nvjVrL~<GoCH!MVvib!uU'
    'fy9q?tJ)YCq1)I6Pz$E&-'
    'bqgi9PDGaG!1)OCvxRBf^yN^l<4?QI^qE#qfABuZRn&AGz5ZqrJiaQH}adWO8?oYHuGuEe*nKzz^QA)q5t8u2Q!I>-'
    'kiL)ao&(zk`*4C-tWl;Yt<R868<B!m%X(EDK?TJgbYEqZ&FX}L2VY-'
    '%<@?Za6ScAY)R{S^RTY?*vt@COE#D9Y<_3sk(YZ?FJN5fg)H8NlMA3vK7`;&O~pBkJoo{9DCVolTmv9=*f#C%QOIKWzpXYbB;!iV'
    '#;o$I|=M<oHzXX0dP6WHizBf-KDDGvJRYp;)fb}9^|zRhJy^mA;?>&DRE_v1D6@7H^9+X=M=)0w9vqN(xE8116Zcq7Bv$v*6J1#`'
    '+Ie7xEfA1^23<Hh!<&7X_?{oG-p(-'
    '<*E3bdxL?P#h*qJ;{bEfg@(*2AKfCaAqD@SMc!+o0k~Cuv)oKb5u+i$KP+d45I+Hf651FpA?Wq%5t-'
    'OM8hbI8G(8UwvmL=0zC8MyW!Qg%U04$6JxwFy@%abg`kUBkBs*;A3tI<9RPsUh7Fdy8uOtaB^%Q{8WvYH!2Zsql4$0+oI;#JiI#|'
    'g^yRdQ<jcw+Yz<bhG0f>Q;6S^@|g3s7C4jQ*=)SK)B_*RwMGSHub{ppy4;D^i~FzL@ZowN;6(;bFA731W9)EeeIzoct-'
    'F|ts(YhQk<*;{yjq^ByD6wX)dQW}b%`?-'
    'T3M=)(ZifL%RuGLWHmpWiw|d7pzhgZJj`qbKi032#`=h5uF%Frm%7$Pdow+BGnc_qra&+Dvn-hY(^(f&oOF@ysEdgXBzs*fWxWt+'
    'VT4(}D&)kf?I=51feZ;}PRQ@?iU5@k4jezNzOh*UT=kb2`y$%aY2MjWTl@KqQ9UNDf!4Pkx?laW&st048W<Q@`+2!<-'
    'Me`lE}oo)O^dtKd0QH8Rhrqm*Ejt4KQ!KZq))JvH>O(Z;zCDjT<BztgAod89dCfK3OiH8z3ch-'
    'c$2nuxic!SbU_92hWsfwHZ%y9Kl})1Ieoa13ZbN?q##2T5^WSXHzx))&zJGqzNom+M#9>M^KFT<8F;a&D<aLck>+L~-'
    'Jdu<)&(e7go^9^@!?uOQeP?Wt1DQHBPpKD$#k)vK756*5iYc~!v0`6E;Umj+Khg>jXCP>PQ}OTJ!zNSP;r&^dZ9gI?s(i=*o-'
    ')n5ogTRjCFB+exw>_7li#1&zES^7dz4Rh_hSMF*(>2k*0E7h?L<-'
    'QyC67k>OwyIb8LA!kR?Zss)+EF?B#+BgXo0A(1%Cz}X2Q2r$&aOfM17bnt9rOUgN4tuxB=@iH+<nd+_&$4ufZ)JTat@k+EYS21r?'
    'vTmA%id!QjzAA`aiO65Y)o#3wI2Ha)VEgtEl;tkMijKxGl^dh0w=QE?e^lR3C3YysjefkQ7jZWjmB*8aGd<>)>iTSPH{$H^Jn4MJ'
    '#V(Y;7jfN5!rA>raqv?7h{-O@#obu{b+E<p2>RYIIdUTDZ>*It)K$TSb8XMu#g@3U(Nn;I-<_2Pa3RTc4Y4>-'
    'T|1skFvYFDE?B^PdquPZ9`<pDpP~_V9ytl=X|o3JrD+($a$mle-gWpVFRD?4ur~X~<LdTfS0rm0HTm7&{eB44ajpKnAYyzQ8>fw@'
    '4om~?CRX8cR5dOJ)~p$74;_`w3}~?U?H?NLJ<>A(`@#)sQf>6GwTV8~1&B3K3S>tqnQ!T1*8tXMPZts|OHuo50b|4><{1ltSF3S6'
    'H3XYF8(_;|J8T_lhwUTmv16nIvIbh<?)JVw=|<GO%Hp-lQ6sLSf3GcEgwhi|ae0U}BCHKCj(MZFPjO<b6HvI6?K0SYC2ANqsteZw'
    'FE?RdKR4zvKVzAf3`>K|akZxtb_D7on|9EI^;$+d*7uK=pytII)D$d3?Q{0=bRNfEg?kI47?*W0#nT7@M#R}%hW%F?QJue3@&Pr('
    'O-=q{)V)~7e0ByV`U-o}K`?XK5XPEN)++&wgUiRq;^nPXsC}`H*DRFAs1?^2t^mrm;_Uc91hW6B9=y&{8&B57QT|QjV-ed4dDfD@'
    'b*Q^J3R7cPE9%Q}o$*Z6XJeX+->K7iel`0hUxh2FCqc_e)cf;HH3|K&FBC1o>!X9v+DVQCXFZf3>5sbCLeDG6-'
    ')gp7fx41RRAwilGjTu6#Q^QB^s%J71#^=H>OO_cg8yer$^S;yu`%$`Z-'
    'j}i3QQ#~&vkW{)~oHKuQ?DV!y*qIjCLR~hK;gU(|AW6q?qeql$#;u(FdmU`;Jh#^gPVoaHaGNhQQgfD0|%N<pgiNAF*-'
    'wfx6Qrm34PY-qvM5dyDFNyb(ty3d*ta)+>}(s&V$Qx)!gAIe{_enrw@@)XZIFdLg}Sf8l4XrT2RO=665z*|cix2i$01_3_^5x}rl'
    'ZaW>t$t~STFYFM=CYpvg^ItT{;<9pqMNBaaJJI1JHu!S5`Tn#YI-3U`XjWNT+7!J(+w)ZiWd|+Ma7StB4<2-'
    'I4ZIrej9xRn=Dlq0Ce+jpOGSuH+(jH5)c+FbW7Oy8|0p+_<c6KyQ_cX;MCmF1n^K~?5erl}5g~{#`rfTc2p-'
    't8nZ=$VkMfM<1^1?Y~EkD#;jtR_5M>-gA-'
    'u2<g8e(||^7tf^JZ|T;Yt%&k@OB68%#DBt>!x;Q`fy|3a(z}HAZ)UDBkfucvG5{GlJEVk**G`M78hnaG8Vhx;sS46$qdBh<sqod-'
    'wM1xB=J>OOdXKwUTr~5=`NJ)?~H8;qNY=z1M}JdGvaJ*EXUu)aj3WAt=w)yZRt+bGM-'
    'I|)`t~kpW(_nlW}2U3l;t0RMfrME%8;Wp}JR_)%q@>9=KmuoTZ+F;?;EgQ!uNA3A!;a{BU9<>fY@~jU>0A^}w6Ws65pZef;&&&e{'
    'kOW`<bVhxOT0;_CHI)D^9kNazaXJMcKOxpcoM+1?PN9QEO9OkZGch5%mcXJrI`Qjj%s0u2ROv&OVBhA(RdA1h-'
    '7JD9<SbzFa26=u?>r87^N>}rT%)^f%(d))2mhyeLd2<bH*4;Zr!J$-}qcS~zG-'
    'F=0NMenfT&a1j5ci+}5zV*6h{q2|7_xKGCJbsM_Z!2r+>of5ic7Ex5bQ-?sj+Sw}p5~^*FM&1nT9&WAOW(U?9B?_Ny7K-'
    'g6mN6DvC)>mMfd7aF$U23TA3o4`?0a|(20TJI2mVLGu26fTLb;@a8y%V9}s~1LxbUOZiEfpjEJ+@sC&t|d%KNuvYn*ae%MLd6SM<'
    '(*N}Fq+eq!jc8fIcMcJcpwy!ys2dU7B{@k&#9x@V~5o%+AQ{!BLl8waLdUfC8+ET`|R~v9-pcev7RoKze5mOx%$Vqg-'
    '#T0+s9U6c*M>8yHZ6w`CK<WC=ycMsMV(#s^k?=NXjQR2I@S`1Fnns+xTE}tN_q*-tw)K3A{W9SX$j3Ww-;wY4LeAaX-'
    '!J(IwQR)PyRE2wxdDY++TmED3gek~yBQc@Nt`Wl))<dgH)mhlB>vUc?38p^cQX|eSqBGM8lWK63!OZzFfl=&_1PS$Ka_1ykNYM|('
    'r?l3{&=yYJLA<hNrx!kq}FG}F1)=t6Gyuk;qKb5v_OrX-*H>EiI`l1kIWmB+!dG}<A9#NR#+tN>pz-'
    'D*@>+;nzlmUuh%i2MZ=$Qe^W<KobB!je^+ZfJ(bKDJ^`;E%p%Rk>-'
    ')1mZ|}`Q>AmUPPREODX(+xl0I}gNSk}@B1!F^TYj_X}$2UP%v^AD9Z+zU(r7qG`4?2DwkB!XOeSg8`qpvEfYw+Y<Rn3yyrPW&>zs'
    '1FS&+(?B5<8!~ty^*Tb#;D4O<g6?RrbCT6%`+G=58^%P04!V8kgp$rODfVnQ*3FGxpUt-%s4RF|AI**}Y*X-'
    'tLO*vDUx^&+1`O26b9rEBbydt-'
    'B)5Qo^P6jT3EjajKmaj<vJJuBLJvi#C9#N`@_c%usimb@Ik8C^|VAMJFbr@Wce}*VA|&)6mKB4Zcs1+6sDcYBCCrjK+<0SFDZDMG'
    '|ZHKx4*EXE_ctCvnx+M)nw2RNP3%{k82;bY>2UPS3*QZ9VZJZ#wp;crhk1&-'
    'amGVN)C28tjX`A$rpNWAU3zW(P~u<W0rXEgexv9*c9P<8f9Z%Fd6*y~XkHRyD$8FJq|=ytybE?{Ch)<BdruJTnai+2cqPBzk^)BA'
    '%a^EK%W!DWCS$-'
    'zQ6bOC)q~W(w{uO~9T`N=#xs(@aN>_LfSl2vVYng$|x?>435;>3FcN9owfP|1f!3)e_Yg2Vr`=2?7n6H!@#rZK=YP)`q~nnYgzm0'
    'Z;c1qz)$`|IlcZUrEKaCGD{-qA}i|Bi?e-'
    'QE+q|UYzDUoSKHhb8~TfeIH`l7bV%<kbitKUYwnYr~A|JV0|nq4z)r%<_$w!R8oDms0-`ZTa(FCTNGw<UUFvP-uhlBK0X)^mPEr{'
    '@iP|q$+1JMQ8tsIU~LO2-'
    'k0Poz{?Bs@$&pUl$@W7l5^ai6Wcj>ab_+)+!%$DOm9Rn$DZk{!s%$%b+JbDhjy6dppA7cTu?C3y*AcD39TOu{cM6${#`e8km>M6d'
    '#+u5P=wnBW!Qcyx5P4L*r5^gwx7Frw-'
    'C4TUnA${6C}^sbv|j#id*BB?7yZHJZzO~>`3EZem(yuoK4!bc|skoG_S6DFdSujU2t>^>#WOO)nl3)6K4hz&c6Feb|_n{yJ}`sGr'
    '>-dEx`)uS=jxNV$HR<uP>MG>sQ~Lij7gGSna2c)q#3g6`+gde!5uZql2Y_yv4pQ_tnRi`KZ6I4A8^sAU&+$b!)@*X-'
    'BPaZDtTUIvFCwNFO`GW!T$P7cPp%I6cuFFHcQiTXCHXD+1(L;@%j~4-Lh^p<Zy-'
    'Ym6mcdRRo9-5KJC{Y~_6CPp7kjpbO{(TuhI1gs7>V-43BYlCH2=K3@8R<vh*-vr+Jy3+dqM16K^X*3=m7>f+opRk<#E%ha@zB-gg'
    '2P^$`)kOJ(j4LJL@xaf=)&z0iM;iwcjd3Z(7^7&H!K|^o6>@A9&te5D5pJb}(!GheyJ-'
    'j(+5G{_{1~@Aw6QA881GN_$BYCs%CAIjyb7&od*itk>xegZ^2B1-'
    'AFwKj{=}&fa>jWxhYdigVPo8w;)oM{jHyo<)`TdqCRDs%L>v1D`QzQ$7TD9xM0$t7$`GYA*8aYp((h+&o%E!2BhAg^$mmX--I>c$'
    '-Ucgt8%yIXasE%_t?Gy;E1JQbdEIPp8M3H9Un6Z4ZH~v|-2<?~>wB!CUt2+42wLv1Ep1naaL(O-!sRJGc)7wKO^D6OUh4b$JDZ5-'
    'z7@z|Uc0ur6Q1^Wu8lNRK<fvikWT=yN@{G|amp&sK1()Oww@4Mf7q?Z!fAf}mu5M2nmS#5ME0$gmg9E~-'
    '!b*eE)Q1Y?3>>;p0RKJVBlI*)%zRma5KXRIqBA@Iqy|9Fx(tp|K2!7F#7u+iL-'
    'v8I7FO{wvkEC#*60~4n(Sd%l8xa^#|H8R!qVEj@H;2uaBJxhS=KN5C^-O;Z(9Y&h|G$PO_PLtJ%-t@iWO5*xkk$TU!`oXDefA-Ny'
    'bT8<d?+Mn3DEP*WWQ7%H$nNFhD1a&ekB%5tV)OEU$w#T#KOX&rI+;%EvE4)K7CTpO8Qw7({wadwtC3u8UBw4*61E|0|KmKN9?rNo'
    'YS18is_!<}VKaeuBad<|rn>0`w4bdk3tim@dP8;S273C7sYadxyIal4&4^|m+zY!%NM$Evr|ejMd)X^1_{PxrPl#IEKloEhwZ{EZ'
    'RV-ro}D3T+ItRp3;V0-3a}P;+gR>}ZciI|gB6NF!++(eIuP7N|Ipgz3#$+fer0c%}6F*;wiZx5i;#UvF#-'
    ')1!`!u!%Xvwdwx2y)YO_tSjfR&U(GU2gkZuU=QbDXDbtIZ%N-'
    '5s>I15b~xO}1{<ObStpuct9b9ja1T@+YmH8>3Jh{qp(SH&Mt2M5Cd?1I*kfm$0=p^G<}h76SRKc*EtEM!V-3#a@G;cJ^NrES-'
    '`fXS)V0vjw&n(so_2FSg)a8BHO8)3CGN}*!s}Imh_sYrnm2V5tHMF%#%G%AtAD4CbH>wt&b8qtGH89L2oTSCYKiswf9AbWU;fRQu'
    'fP6UTC*=5mfqk0_rus<c?L#$t@FS9Ue7qx$M(h(vA%GFX?6B+<GS+g4%K@{S-{HB_`nZ(Mlvl4XL<+3dXOX0Mm1yYWYTl-'
    '0%HfF)Hw5{E$mFOLG7({WcRYc!Hxzv(%FRiHNb;~F1R}04(nPOVSRgJY-'
    'n$SjofB+Fv0pZMmRIX0*~f8;bbpk9P46?6FtmuxT8MyC7PjVPivf=<_~Ly0_h$qgqzE8ajF+ypBaZ;2?`ueG{TW2;xj>x;_PGzXK'
    'o5z>3-wFCf3q>YW9VSc*eZZSb^o8%<%E*SR6>Q#{Sky9PD6--OXiqyfy+4=KE6)@qQaaX`SQEg^_r1Y!vph?_-'
    'qZDC5%6PJ%}h+?mRHeUcR(O|!<M={9&c)e85gSmG9so#|zQ6J3pPoRm#@_O(*s)F3;2%;}GfsUe6r*Tt?-'
    '@qRGcsKL)D$ZC!J14D7Br4Fw#VGU=9Q++H@c_a?g;uu@?6}Z`4eZO&Btiag>;)VGz`94G)?rSc`oduzIzB)?sCB2zn=8ks8-'
    '5E~E?o6JOOeD(gVv0l5`=JiTIMT@khe`Wd>f>ChGpY{8vOd#Cs+$4YS*wsKaF#m}hkI}?+sGxJ_BPk0o|@rFMiA=+ZOrkOV<Y3T5'
    'A*RS8QyraKN9zZKIYhw>~SaE0%wITsDtB-'
    'p$FSAPg&@XQpU4LD+To|em_%5>x#s?ex%>2;~3BSxzvUm3!EwaKR<tluf*TJ5YJFIthK~<i9Y|$^soNW-bpOhe5hSQW7iImR!@u8'
    '*Z~L3khj<j{$}#Kzx_$!@U;f3-w|io{hF{AQ$H6Y;VeS=DV~Y-Als9znbVKQ<>9utlx&16gG_OuuQ3XixngIM1-'
    'i&|&{bcCo`!1b!PwDRsfToD1<nt!!1JA*adVs_E+!k`(qJ>3?yh9b<cl|(A`r(IFy2)kA;x+*m+pxVmnPy|A46OmV1f$+OmU{S0m'
    '=@w#*x8J@X%)+#=LP}h&65v@|E5XcsiOGHD*oJ$pY2aCrUh??`Mch15I$gw-PV5gfX7^Fb5JiGlHMKSg#*}vNNM_zNeD1nBxlDUK'
    'wDFo2iy~vnLoQdYfWFxB(VKkRlB*pZga_SfF5u6E3HivVT&4b6gx~i3@#<aC>Gbs;;DANl#})8*5{hhk|*)Psq<|gI6a<;!<xpt`'
    '0HhwI;ZpYK_XHahS^5#h>!rj8lEa+3iWVIVDiy>r#q2a(d|F>53q{SQUm?3k4h$D$Mhgp=hNuZl;;xLb56OH^bGz=D0E30y(Us1#'
    'cHq%y6csA@ZiWNjOVn?Ks>`th-'
    'X<46M&Cj<82gZx#D6!P#y~6m1B_(*<6fZ#~SSFI&%iI>=g|`HCqrV)e0{@pu{ISQh<f$&qfjJ<*NxX-plM<5YJ;Jj@Kh%jJH=nes'
    '2<><Qyp81wdTL_DMI`Ktf^#h+b!@n3kJ^1uBV7_qHbYd!ko2FEbzcQgF8doC(dUl)V(K2Gvi&gPAdYH9s!*szBD{SSKkkM|G5@n{'
    'pNJ`?Y8Q|FE9_vCo9KHJvcigPm_cP7~3PO1s+jy6Z$FjJJQb;p68R`8MO!Ah)ulFMN$wv16uDixd+`j{D{!n;djaeuZuZVXl7&KT'
    'l-xFL$y`=M}|A9F`tq&h35y6N0xPgGu|tqn6m?nt&9MH*>}cLySIVu%B=qQVMqJuC>d#$8R`c#iWJX+oSOTB7P)SKLjvK^}R$J=z'
    'Sp!wgWmgL&gDPxupOvov|*b>gi2Tq<s)Fg}bl$1RR^YorP8PqIeY?oh0aP@(<LjnPR*8=duZ&|RjB>CST8n`Ot?;)(0SEOB$VC3$'
    '0<8*Phg^dF`B;&F4bE4*l@v%U2ZZlR6B&8<;-'
    'dN{{XATP}lxg$8%cpE96O^IeaQ;Bs~Dzr9JVWI|S59bF{xBBGY0yl;jqj0r19xw8O$hUs~qa1zBW!T={6fZY=;?^j0+)gv6PAza}'
    'tOasYIWMGJqtw?vn(wZ`nNqqBBG!Xsir=Y;v)hxLaC4}kq~~h`)${Rqwk!OM<d{z#@1hTL)mLE%Yl+Ux*ON%?bQ)tJYvwoSM&iLt'
    'FJ5oLF)eYG{v&^7AWD|{BGQ`i%v&kF$3gh)v&`ScdXSY;-sn;rDdO3`%6$Hto>l(;l`DQtoc)W0v#lOGE4F%dk&a*N`rG<-'
    'jyKcd|D|m0(C^E35B)xGZm%DKyT1#wcUS&iOV^}LlNcHB=wELy9`I8E30X-'
    '${P45vn22ZDu_iSWZCN8F+T&~|dmI+;S7c4%MVxKzOPt*qkEaVA@MNYbp3G)GIL#DgTRd=#HG!3m0xjs1lNp=(+9)u<UWL)lYMhP'
    'mSE1t41Qe{Iy-YX6vw4=h))=Kb1BtT$gb-(GF5>raUF1x1NA->IcsR`jPi9%-'
    '=^RUrXO4;^Q8?7!25!XeEEgFj`B>0jdt#lx412;<2ryvX(Z&ST=X>DULObc%HNoS<DMom+Hw5>ldmxax<pMt=1R3e!266WB>L@&('
    'Vu+`+#Tb-lh8dpCw?aAN*-FZ7p{InSN=aK&!a}Y<Gd*4GY-'
    '@`5S4ZQ?Tw6Tl7!M{};M!12+#X|sw+EWw5@U8K^^g&uPrt6q+NLGmo*#_+6O@$43Xf-)<MCX^vm-H>8e@t;@_na;3T-'
    'V^m=LGV8w*y4;PF&7Uyml6;N>PSJXz?8KtnxrV@~F$Qec#=91j?)-tGv%vso6%XP?hzTahf)+c_L-'
    'x+yX0fy#Z+QhheWm3X#dt<+WEY!dr)mgYg|>A_@Uyx#7QyHg$EuF%7H7dh4i$RKa5f~=7eDs3f{+6rj@q{QqnIV#Q#!m~^_=G5YP'
    'OFWoDJ~s!TIMWB=R&v(CN@+dF3D)H|dOBgbhYr@pJEMT{EZS576D!APTpaS<-'
    'aamW_;VOzk^B3Phk{pC?g_G%))oFj*vszxb&C&IdcAqRtJ$r!I$A$9Joh|3s(I<un3s=6hZQ{<6ISwUT;$7#BZCXq2I)U5o)%O1E'
    'Iszs<FQdMACGJHDzCriD@T>AdSA~#aUVo_FX}pfC6>6e4yQlc6DorTeeUMoBA$&#{$e}i&oM>*d<)tQakk9^dy`Dzqt_TN`g*K=b'
    'm7H%UDVQ^3T-$jb&%QKfiY?-iq`oNWAu9q#kEE#+Z8~Z`J<`1cqbie0p@dOCb*$GcPyUHHAlfhD-'
    '!Kzt_9xg4#Md)Px#S>9Tn`Kd8xk%W38bao{S$3N?mN}=Y;p!t%)-$Je_BT`~_khW9ETDbl+|WU~W0h-'
    'H<qwA$LJIDzA^CO&Ut$2zj2(F-QI)E4<$qf<>_g^e-wbV4WiJv_SU%!}r?Q+RX|zcjloW!x07ZiOYEwYF{wR1n&-q<Kj3cj-'
    '$YI#*Zj#T@-'
    'C<%~(E+cveyl(as#t7FeVDXbk2gm?4lDJ{KlKEaey*r;u`n!gV2dHq#LK^hZyo8{^d$FFdFHhM3AR&{~EN;;f^Q61!WP;>`|!6lL'
    '0?fNcxdZ^3*^$|Cj!=FISd`NqdRQRwI{M-S>aj&XBE4@<_)$;i)iA(l-'
    'f8N^(^+U$uZOZ?EoQ=h&?2VV4hcAQgd4VhC1!OUF`4{<}qg&}yp+)cV(j3@M5x{bWBmTPLEhg3%yc8hzHK4J}tcxQwTHnwy{VTv1'
    '?Qvb`l29>>=9$T_0+~{Ig9j$-'
    'Mir4x^kg(s9Os(Hn?su9|bH9Ie<$<81Pp4~r`}d4<*zWQBk`=c8m&aSSf4HmpBh>5wN*Ce7iT3kw$k*@vI(zAvv(m|-'
    '?Fy2eaWq1XvvCHvoM4EPF$S1J{oUwbCcO{yT!InKw=%|DFZ!vU^>DaP5DqpoL<((wzOOMB2U%cYpe2@tSiwbQfUSKvH@DL8Y_UD<'
    'h4#p~k)C&6<ACfDUN||*4>#rn<Hp<&T%Q|?t8<#*{M1l9-'
    'q?(GHkf`jfOBF@n>3=GnKKp;XS)MXv@`%=X1eHLV<4^5I6K}I)i;SV+WfQm!Z(}pI#cQUo9sl^>X95H6t^<MacgN5ZY^tu+sh+yC'
    'o>#nIRjC+(j8A`7~ttlBVvuQV+P~dE?-=u{kyYX?B`?(f8yZQf-ro%Hd5jvpY|!_5qN%{VTbqon_w2}QxBzh2evtLKyxhevta(L!'
    'nVG)sJlCx{>Fjr%_Mt%zQ|hANjY(Lc9cEbReI>{V8Fal2QM1n>?vc8z?m4Y`dBRH5oa!}x7LM<{85Rqv2rP%37kEhX)NLFG2_jvt'
    '==eF?t=((1$uheVos11jI>o4X`_dn!8UlkEr9s4(vYQ^IEIL~FV?sbXA$T^TaTq*3Z@Keds|AspXFz|N^|mrx)Su5*e*NT0k4mAz'
    '{8axc(6JGk4aBfh2sgg4_8E>a7%N1xIrG*a6V@+=JFaz&ofO>y44rO8J>)1GIVt?!TbPoO!YCtTz@m9*>T)>7ZfDBqAB^9N15-'
    'nGr}x4+4F`rUYe;=)|_s(qc$gM?8n2tODp&JTdM1#zr%Wb&2uefTm217R@!bV$#S`Z=VQcs$7)c!r{>L-6jbi@-'
    '~W1*^;psFP+O}uJDVERt#sF}&hnSlt?|;WTjHi$H`rXaZke~NZj~>O`N`{6`{>oB*~;ovjTOjFX^KNJ#u#m*i#r26Q8+OYcLy=vq'
    'y{70){OQ=adU@BvEuO*U5y_!=lmGsZFUD#=8mA<4q=QKj>;P&NvYf)fy%rIC|c`}CsP$DSZswCS;54X@PCHP=a@IH2t=@nHfBZIA'
    'k12coXH-*y-'
    'A!m#)`SjdzQJ<_U$D+2)w;N*B4c}Y3lxOYKY@~yqSjQE4|sq2t})0P?Sa6TWF4l(+%);w>Pd%aH37?VpY5Yf=p$&HoFP=9l_j6#c'
    'LQl7FbGDxXb|+2g5KaM203-'
    'MtC^HpS6`Q9uM<JoP#O0^s!|cK8rYWBo62c<`|QB{d{x0KNg9cG<*0kFU@RY$#H(h)3wcsvq8j*K5bH8iZKO?ZBcb35|ilH0?hSM'
    'lID&?PYX;Gzn|Sr$Mdzpcr>vw+cQ6(ZX)6A<w`&4w|MdQmhuMpBAhWih&AJECmr0I>58{IspA<Y67B^)pK+`wGmMEdSA5(RhK{a!'
    '7!zWHPA(Q$+1rAp!!#+L3Em4=x>0vtoKIp+%u9AxR5GrLc>nRnXo)IsjKRn2V^EPhnLbmDr9{CZOV+CXl--0mH{;n3Ka{TUW*nDe'
    'V@D6XNcG44q5gO|E);8;m?1OD9uImsA<#&H6nlB?R@&x72YK;e!=GAAwAPJEb5xprSZ|(CozwPh&B>T6?^kQde#v@mwL(kh?qZjH'
    'D4m6x-'
    '0nEox6$l|=Qk%fCG2VIhQ%S4HEE9e*bwJ{buqSB6K#uiadt@eHo+)YV{B~Yf)%VIob(NFbYM8Ln;Rp|QU`lu&9Jw*1@?vNGEJ5vS'
    'gh9<&&6Emh=OHKc)7m=3YOSOxxKKjhCcBL{hJ`+8z0l(J)Tbcnxl?Mcc<Iq&B@NVFihlhCd?yUad)B<qHI*?Yav4rbD9fj4k+2$h'
    'PjXpZl<c3cSYmj;sE50R!O;?h)<6hub#{_;27M_((KRBmvY4i(+qKMelT9`>4nRK4De#P4Q;^<X9u#jW9~E2RVl4=yfiI<xlb?pW'
    'q-Unm_(Z)mgiV7AGE^<#<Llb`qDEeC!+MQx2YboBlHkzEN5;i;@Mo}XE?JaBBnP+plC}Bo=h`fJd5~0%)ND3UCW*=y8E2I-'
    'Tm&@cFvB#a$h(s+#N!22oNA4?nV+KM2Wk*yDM=e#NFN9cCzChAmfdyMfOggd;fXob@%Cf-'
    '$>0hsX0r3HfPNm^c%eqVGwI;6^Jy~#Jwe{_;9?V^sRo~)rI#Dl<oMuo3fl?LKtQL3`6DyE?SJtGuiz{+KQ*EbJ^G7xI04Fi7@=a;'
    '{?jt0LG@r($rWUt7Gh>LTi%(dpmgG&Bj>TJU=O8kLmk9+sHAR;Z1+j2cOo*qb2>8B5(2inE}fg1H4|}5Rd2iFyz+Y&b&J8uY6qWt'
    'Kqm%cZzWvr<Z<#!1w<Ct)FSfg`aq1oG)G<?1ZD;s6Qxc59j;h;Yb_xkscGmbvT}`#GXtO_T<|z-'
    'c}3q(!FuBy&od=3KWI9U}c&Y26BGxZs3D0X>RE4s+b|>@7oowE#5CNd;R##@4x%s$(cU?OT4VR*Zn6&<?*}|uQtRi65pDMZ_ciFw'
    'DZ^8Y44N&x|=V`GA)(U6KF&FhT%d}7hG!TPJQA*KgEF6l*4Bw5xAIdK(y6}-'
    'Q7~KpK><LONG_3_Vpl=$05!Bo_c*}>cHboaCKZTs;=~4>W?FZMm(KG-'
    '6>+5Y4*6_0b?TjZx`wJ$#eWI=GM9XF4))6!g)cxJDbPtO;{YSVVq?^FE6H66NW__uq|7Qd(&*VJ;jFI%~_9TdR!e&8Q?wdPpQ8D_'
    'cEsa@SE|{9m?~uB3G0*@x<A_^qUsgaIl?8?l0=cSZG|B5uuC&&x{Gfo3eb|o|VA4-3zDtP_73$ab9}j!<KkVO*bLcnR1`ac%*u-'
    '#2CgEE9pO1p6$;1d*jY110Jqwg35E9v9~S#!sSu4XC8>4JWmQ$Bau4m$%+hoJl=tN!h)}7`r+~zf1DZMjH-j_7@uvC>p`yO>g2u!'
    'B^g@aVjtX|7KzViMVyv~LoM|53&R;VhEVQR7(#hDk)_496fNqz8W613%e5y@=0@S=nkZ>6&y~31^NAwdni7BmJ>5~cIUa4o^yukl'
    'Kogq@T|<r7S&!uoc9+jU4zx4iaG?|R8sqM1PSOvQ{V7t>-'
    '#_+w^?5N4r+QgY)>6kYHQ>PvXY6lh#DZAH%O?7TQF_)>haE{el#2ZhLX}vO<%`=L{Sm?VU|OOD=bE@+u)iKR+j)IH-'
    'q5A8r;B3zk8<_5e(rd&#N{8vBl%A&eb#(j9h7JPraI#9OCs#=B1YR3xf8quKUVF^-'
    'ZnjBe;w^qZ47jG#2^nlZ`H6MGbRS8Fv(8|Z=DI{-'
    'IKAu9{omlrIfGTgy66!Pu0rxjcYnsfzvH;X|N~uG^L*6_+K8(aiMP~o&iWq{2?Xo%hW0%Y}y_AK_~iH@pPU$4s|eMG-HPLRwXR8)'
    'hKeaf5Q~7QlY<1g-w+Ir}P&u4iWQ)c5|{t#sK!R%)ga!PuSAm$`(GH6*oqiak{TT%C>l)JcT-=o0}T08u48eeKm_%V-bS)d-'
    'HItqXOF+I$(D*9d3+plFxZQZcV_XbR!b2Vvm2Z=ch(KqmGqw=7P#&P2{tT2ji?b-'
    'ouQ|EsfaRM2}zAhU0KQPedElm?rik_E0lE%fY9U9i^?<++2q>`8r%4;f`;Ib1<X8nKn|3YxT8K&IZ)e182M9=EN}UZKcDmCMF!?-'
    '2HWBC>~A^LOkv1&=56_W!cv>Es52`qB5eZhXw~)yW-j6Q29*fbWbC;H_>2It`_Hq`B2W{C}%np2N=-'
    '6%Yg9O3dT!n%#SzV%3v4V8s~zOJ&n>YxjWu0V*!Z?KjQcPzRTnL9FN-'
    '^&ojL(crw!khgi>1fogQ*cp7V|F_!l1NQU50pk2$>V_}F`cjbo%g?`d6$Tcf5*u6G7SZMpb94m&|)M#T-P57U*3-'
    'R~3@WTpUzn4pF+V9UjOG+f~{ZD&ahvyt@6@)!4{VN9r8fdR=*xM!)+Zy>|Z|h(zPIbq`7+0JqPQ>;ccLZqZHx?zMobg$IcNKOd+h'
    't5Z@SO-bTiu>=cD^}YZ%f3@+0l5sG7cYh)xm4(e(@~u&E{x3HboJU^kbr`kE7-BYk^Hd=LX<Jkp;6OIrp7a2v(|5-'
    '&u{(?B_`tUa;vj$kk8}cvIdR>hSAge|*>;gV&{z_Iqp;WyIL;`x{u!#_Do5MBy#tz89;4si#dC8LUBbj%l!3gHB#rY)vsBmNC(li'
    'Q%X`)sV4<FD_4Fd`{o;O=&3JY>7r?c`|0yGcsP+N`5NA+a%;n$ldxbUX+DacqPi)5Q@jk!*Om>7#=PQ#g{{=I5XG>b?N_34OJnTa'
    'mv$WN%Fh%Uzgi(g|c#Ewm)8#`U6L@FqLv9zCXK`qeWv^9Y*F`7y}pK_3l($o9c}lGXwErjo81T4xY~w>vMH--'
    'wk2U1lP`P)+?7b*I%KL`ts@oKfEms!mmqwadUbI?#&6sr(JQV;`nro)S)QAh_NAhcqteQI69!0n@a9!bY+MO-toHErR>+zXbJJYK'
    's?KQ^IJ-k+9CS*)%qy=7_SS(A?mV;L27hyRw7!XMqP~(s{|K~*v~0hi$j?@EU1>VN1gpq*Q~+l>>!-(8jbQc;k1Jh-)1FwVqCP-l'
    'lPM{4y?`g+FxX>;Uo5UEa#lY|FFG?%d73#@f@ezQ}s<aP)}bu$XkV-'
    'P5p7Ukuy%_S#Z9<ij~nCEEM0|b@Jz!iSNFQ*wsbs`z_>5Nn1}DOQdg-'
    'WapU>`xdNk=Zq6wJ+Z5;2ljXIM0qE1OtkaF?)FUSj|%*D+|EPhl_{}Ptnq2<jsu-sF(Xogt{jtits3dn=Nsd-nBb$KZ3&iZ7CaSV'
    '&l@F1dn>TNwKER)^p@q6b@0OO4z_C8k9P^Q_mY3#$+EY$VcO9Xhda4Rz99Pi2vaJNZdA#=mv*N!?s7BYcux;(Z^;<6g_ZSk!sZsv'
    '*wD-g>zg{Eyp;uW7%QbX>!qCSNYUUZ(`3%+r7igPj_xRJ?u;$1Tv)CP4t90LzCt(b>*S7O-'
    'CdFFVZgWm1rj|qINr+@r7c{sU91D8@4c^s3$`@3VqY6qj9}~%p;h53{p7|jI*e`Xg3BcV*wVtCb#lQD=GofPm34H%)m}Cfgt=mLX'
    'f-bZ$7L_)a8FM)e*UuxO{{9#ZkEy24SRUq(XJji(!~Si9E;1{-'
    'O!b`s{{SUg;7Qf4Y$CZeVop+M|o?oo;u}NkvqrB3uWyDIHpX0hkcwSs>gh1Tl=^lXzwoHXLfZ`BE_IZDzTjYLpl9gvH!)cWR2X{U'
    'C7z;9Dh9S5{LxG`;!u^xZ1>uqYa#Kw!jICV)PgnY-DWXffey4wAIv#{U5W(cZuLR{9V?+`;8+4bva{c$A<drD@%M0(nlQXufqWPG'
    '2;BFKqK|M1!ICu(tmJP(7ty~6#MI=ubUFvQ}oo~dbv;f0rpWHCj;8MYcYiWW-qfNimTDf;)p(0!O8j^j_7R_=c-eu-_yQM_Va^0R'
    'G1i|MX*AFWP?ij?nkmXFDYk-'
    '3d3=vz8SqemGawCu?}G@$FPe<Avs|CP&NhnIx8gld_PxRelgL55c$UhXfY$ogh&nTnWuqmvhxsbq^$W;=N8k~>d(A=>F4wzig`_U'
    'GvjlULbj>7lLo0SS}9+<Xg3bAAH;KrCT10SSLYSih<glRJqEfcFqnNOcnZbdJ)?t^@TXoEe5isyxSy-N-'
    'o02~!4*>C?1+X|4eDBTxJvuf!c&hdvG$6-'
    'eOHqsig^ESM9=E}9p$Y?nBE}$v7;FpsS9^g&Q?Zi5w27r*Jj4TXp`)x64s+X>(fv2<|;AVLy5XZ4Z4MxFg?PA!}Mw9)G;EEetJ`9'
    '#!m5il(^gbQTD6T_r4X!%Id!Vz5l<X7xN8e`$qUOCZk`Hu2W-'
    'Ej9ShavG?b0DQh~(0W>|(5sPTg9(E2yqD99sp+6sNzyPs_d7$t)O^nq{-$wfDE4sRBEBl5xH^cfu-'
    'K9a9<`O@x!++;~AHs%yhdmzq{kZ!4KZ*3&gq+;hBU5m-YjEZDq7d9D3c}$Q-'
    'WU;P#jQRuxY{KcSGtDadiM}ain2iSvjSzE>tIKk8GR^Aha0-!SW{2=-'
    'T8@Z9pWfwu^KJsm>PMMjXcI5`9wpL8U+I8zl4hCRs6dh;&&sSZ)6hlRErea$3$MgKAt{&juD5mDQ6t3)5Xy^-_(jDjEC5_2-'
    'RzmO&_Cx^Si*JK|`}01tR6W<UK9bzr~(0qJF~n=ilmy_t?BXfpdLVt5Do2@{@atZcjH*uPCH0FEDA)nDuE&|F8+sm}tQHDC!x>xm'
    '$-e;&_&wGeYoFMYA0dv;&QKT_av6u5D(izTRyAhPu8%4G+ecVjZqnht`DWnmK9Z-'
    'x@N1KJy6(IgZhawbKUNs;`qA6Smq)*`IktL*{SH>zWXatoHUAYpF0MTr2IF;D|UVzB{SI`}2MtdK0oNde+H4F8M@#_HnjREyvBvk'
    '$NT42@7Mzy38p0H+n3Hr+m;)Pi9=uSk&KK-KW)P_~Y2JK8^kYqTfZnDE4Ix`+0SwN^&>~o-M&EDC&1C-'
    'wEg22V=UwBj%?0;C6dI`HXc=eQ(_192^_&gggC{ajSbIt`$Y%UU4MGgqcy^E~@hNh@?-'
    '~x<`H;<fA(If02hjRPQ78$G?@GJJ>xT@jzpLED2Lqu8PrOZLAhc!&J0kPS~2`jfITS7e>$riqfGE<1tMQ@t!&cJJU?)OPe>Jf1l>'
    '(h?P+atcjw3$9{46*V@qksWwbC9ijV^1N47(fZ@-MF#K$Xk+NzOX$?EX-_5lYFxODP!2IHGCPK$+{27N&^-*Aj_`WPmiN#?`$*-'
    '`!fe+Ty(PD8pefbC#+F4c5{j7wA_cr}m+=pfTJMYDNSZk|Tt^(SB7xi+KbuluJiRY{=Q_C{L6%Mo;4p^9B!{%%k_JIQyM=0S{t2W'
    'gCRs))Ut--V=?;+a5_?`XW%=u{Ld{^<lbu<oG#JbHCYx6=Cj5{1<S<bw_Gv~aAQVZwWYSxX{^FF$N=e_<^3qB5x80+Hzciu<O`lx'
    'v?Q!OR$%e*yIFxOPU%IlSXQm}6wu{Kgkxo|+Of2k$=N#t{<JvY@<!@&GnwoS{vSN@v=`g=KInfR`ce%PW=M@$K%t)solr(RLge-'
    'v%du}lF`wt@X;uBn8Y?d$HX!}wq`mZ!U6S#(V-'
    'i(&tG+Q&r8Hi%TmJ`@mr>+GnO*NU+<h;w4RtN*6weP#diw^t1Z4D(W8ag++PS+51G*YXGj=Z})(sKgY;j>Ft*V_q6#&bEFC*V_3H'
    'SJ1y4>}$fdOgF5KQqwl;u#UP{@QKe&_QsmJCM@C{Ewm~x{iTfk;SYcJ(;utxpCN1CW5DMlQ~%}pjHV6W%x%%=*Xd0geVo^%@tXR+'
    '1-m-NH+Vm%al!Lx1qHuOZ`h=AL92#kEqo`B@UMjdUVp9{;#&iw0%~G(pg;`__5B$Gd}^Yftp@trYN6QX2(zPtF-'
    ';uy*R!CPD`Vq$XDrF^#iBG{EMR+=CA(uynmd*!xnMl)%<6OxtWI^uYMvA6suZ{1k!r{KOn1x(HDGp>8EbjGCcPRN9{igpO6%FMj#'
    'wko96!v9v0z22Csx<<#tO>C%1m#p&GN?jEE`IRjoIE<mubV2Odrgw>&_USb2-$ASxGFXt{avlyP=f#-'
    'k9ZyP1#<QD=%!w_Qd=+3nuufu{6;YE7H9fmwK^nK3G7^PVwTk?wDG~4NF<~(o7Fbl)Uv$vVJR>e+louG|2<Yh;`|n*vPtXs^^KdD'
    'K41c%Xt-T##G*8Ix&-ZW)X9V1u34g-fLwWy%>Aw8JAkHAxpHwOP*iOewv-&f^l)Kn8h}%%-'
    '}WD^NU#LQGOcsgQt9EwIt1xvca|_dth2!4@^z4V^)d{Q)68*iT%7jON@yd`_P^B=9q}FN%LT8hZsN6#+l)IIgYDY{%Y1^4coJd<G'
    'GyIE#vi~POH-Fn7}%$Ok`iMFU1(H%@AYAdZw{2Qv`S{#=4#dW=EPZHN?n#-'
    'n=*GPO3NNaqi4bvat<57#?iJ(t5OK9Rd(ZIm>rbVT6Be4D|jP!~AMsWMHk|5mXZcef~_HQloO9ui{%*55@T(_rCdqUA9a_9O3^LJ'
    'ZgVs3}#=4e|u0J>*JC*JS>jFy`GVH-Zv7<>M|y89*AfCqj9TS81B>NUhf`@z0EvucCZT`mnPxCig?^z8jHJ2VsK|kH0~^o!R^Ha&'
    ')r)Yj;)<6^lu!oy<<G~XIW%?a9OMe8J>y@9Yb)Xb13HJ1)@*9CwfJ>BZq!S-'
    '$Xz3isSECPZY;`5bh|Bv7;A%_u}u8L@yM$>d?Z+gno6IH=gHtkKPGh=v~(veUg08Kh+QYQ~WTtARJqAoG_`rFM8Isp;sN|A!M51j'
    'ebeYml}le4Z?AmZ9mxD7vsWAxYRiW=Q{XH4#~w0{L!2D@6T&W5_#`LUkpz1MTbBuvJ8w<qFga9%O9sY1mYU~X0hhwM%Q3m?i7G~o'
    '&7P7vd}BW4fXVl2mP!VknD#NmRnMn_hKDNL_HFGScVOKSw^=A7sNW$!o+wdJm?XE3#`l4uA#V4DC!i1BW;5)BGVsz*hfRz#sXIZn'
    'tGbiFW#H|#D0ho{YE)z!14?Iv9WnD`yvnn*)OeZM#L%{(KF6Vme)VQ7eg|Fu%m4#t`r8~YzG0hoAnnw@k1DA56$pK54N#b_P_n!J'
    'y}lASTFR9@<0#XYeSwV`%Q<UXg8E3`=AfUp?8A4zl-D9egTeaZ;n+D=1HNg?Gj?;c-'
    'uH0o)U5#<HT6I@%}`tn;c&e12=ZnV@R?uhUbLgP=_#FEevL#MBweHG;E@rE)($?`#nZS`<AN2{W)Q{w>p_~GJ&W=#Br{2zAmeS+e'
    '_kcZ&jVDi&OkDEkk#)`irzbitj!7FE}?p?^>sBUC^R+vv>cjvb3=O`LCC??`!aH6bG6PX6rt0j;dL)HP+$l?zq|&<GmFXYm&{Chf'
    '@_5JL@=9>`ip6m>;C9=;!fs)x#BWxV5Dz9&boM)rnYqIuMD^2cz)iXgqK(1CKUk;O^==I5Er(o*E5ycTGfjrbY6QtxK|CbzL(y#X'
    '4elT@}2Qj%eC438RKK!018w7}_rfL;GeD8P&+dFs8$+F|1EIk%7?zvM{ow9)|X@pBvgIjY#FOKpKYhPRH0$jbIC~VX&<x0!=z}FV'
    '4mAf!P?$Ylie@equzwObqXx1f9W5Uxa>BXieG>Pu%Dgg$?w7_9ZD0F231l9E)N7(=ezwS(Y=D*Nq&IjnRYaV>n^9m@z%57Ir5%Vs'
    'oqmV|E7|PF7&BM@_Wi+!(}bhxZZJrpU5~v0cOaXJJG&hWD#i-'
    '8NDG6pR^>gThA980lRLdy|w{$NpL$qmb)pCexoVSuGegC<jCOWMcG?1{gIc7lZqzVqotSj2N1W#;wy4&ba1!7GqwE5_L0UFk)~$m'
    'Ys~z1Jl_DY0RI6(IXooAUXoAofSBi;)qRgj@TCO2#&eriI1Zn931J7Q6n3$ta`G}!}?`mDAU3GJ!)hDA`*kp##{qwMg<x)t&1_k8'
    '^}Dv`)AwR^#knVnTatRKamdWEymS;PX1lysZRUb)6oM(Kj&fe*yeEYrLLo|v@hAtQ@knN6*K8WiRbzc3j<My@%gAM4ZfaehD(c5@'
    '##<!z8p)&=c7sZe7G);lkoLq8m=r#sCv345Yy_Lgq(f<#@f46r}j5q-'
    'I@%%8U7WI2BA0Y>%Z2}_W9BO`~UpCraj*KX?DDeX=13UVi^6J{$A>D6RFQf2btvFUDN50j1ACZiaf{TpxU^zh_-'
    '80B<@cC8J|x#g4pls%bij9aAgQS?)JmuB`&x($BI)WM)(-?@_FN~H0oOsC&g>9JW6fnu}Ie=-'
    'm1s(X{kWv)@m+R!Tl<DR`*n+jDOqxJ1RuFi|H<V`rF^W|K7pBZ3jNi=WQAwhdQ&rO^H+w1D<RXe72{E6T~4qSF7N1y<3bKE!<Gxs'
    'l!~xOj8rwajRD}b|xz1x`RyCv3yhv@L{FB{4czJ#ZH!WkjEQPv8@r(d@NWLBRDtJ*q)@pp)@V}Fg|IW7lCJw*4a5~zwG$E-'
    'WA{LT~-YqR|!<N?b|jyIn^7D;;b0tr^5bfzUY0a8qAB-AU((m9PepwN7a7j7ZChIM}c?quwigr`+meZ2GqBzF{3yf_{92Gv5zbF+'
    '4GCMALirijBsRoX)rB9g9B-'
    '5>`vBTZ<<E(dB!W$D9RCgw@$O?uM%U!>#Gjh`}%fI^lRXUE*_3(;G)5Xk#TJ2I{R3PdR1{eEBE}zc8d0W-C5m-'
    ')nh2e`L{7Iw_hi(Ewf+$egUw*IkLmuFd{^Qli7Ot4t8CP8nYNj3Sa$xM?b{sH5ikl#^)mixH8QwIcmOKABeBFhT+StQFybz9^S6k'
    ';Ko#a)zgKHVHy}Ni|>~I@gILO)~y@2{mP!csJh&!;{D}fJYDNq^=y%ARsCSg>%aeJ$B@7K{Taz$WzUYa54F%|s9ce3#q4DFZ#TPz'
    ';%qB#oNw!kQ!RZkHpDD>XOA|rVP|q}+*p`EyOn|uJ3R62<zgHh-'
    'w>ON;_&(T20S}40yid^IQ%vo>1~F$PK&b63D}cvLJ8%pjPfPkPm4a<CwZAPSl8Ya6}RW$<=)nKxho&9${OJ19)X6{sX#tnmi<S(_'
    '~G1(vOJmR#jZR&+ng@<rN27T8*$oN7!s&Mg2fSsM}?yD$u{O~iRas!;Mc8rc)l?mpRbR_t=SRqF)A@FNQs$=p14^YjqM2v`Q2{1M'
    'JM-fthhN3FUy<a<+e;-'
    'n<@D~Kb$SXg<+9$FXKhAV*d^$j%8>Vx2n*Xam0h0%fSm+uUwWZ+R+HF$_pf3mN)zlc(u3SH~hLI9beCOz^(G`$c-'
    '>#LWq!E4a$?%m=`VhpK9XfoLqdqI}5*VNn#)H-eryPa$hUz@=h3^VUT;HT*wmZuJm$$kcwLi@ak9}-n$WA>}-'
    'VRn=|m@a3NIy=Wm2oeh+&xQ$_tE-chNsF;0y*wNCCg{AvFnygfI-&RfOnM8CZ`+!P--q@p=vt$u-'
    '8`mQ=mYw5&trsG9<WBkf~660YX$LcokDX9Ma17!OPs`34}k;IF#0zBWEi?@gJaCfvf;>A9(j044b5b>V+NIf0q1UX`1x)1Kr-xcr'
    'XN79B@oo<28du*t@(h)B&&&1j`AviU+1FF81;nJ+Sc)QM2^=^X~=GQk}wTEOsH5@jy3ve;(>$~Fx_;e~48@m{R!~S2(`n%yD{!P8'
    '~`@V{Qt(+~7QCR5fR8IG+g}I5Y-}W+=S{_^r%flS8I7q~k8f?#D986umCcY-FQO>@e%)+}(Za6q33X9TI)DN!II~#F*`v{b^Q&1J'
    'T;y_Omyy!QU71j~^q++0_UCwqUSMQB3_Pe6~DedYd_hNd)c(3yQRJlI&#%L2>m3rdEY7fafB+?hF-'
    'R)TAhF>Mz?J3VaU*UwOO9LdI?Ze3iJYEohU+AM}IIHFQ-'
    'a7Q1j*Je)*9$}OnD+Sd*<xHDCf2g*@M>eE<S1Fz!G<7}63f%Qaicf}TjLef?^+}pG+5Ni9k??M&sNy*Y;_{Oob7=NeQV*D(nMSuA'
    'BjM%qg;n_EM0@)zK$qJ3&4v<Yf<@N8J-'
    'Egvo)Tqr&~2V<Zp?!0v<o4?s&P*9k15g@Vqn<RrC>_9qET=@h+GYtd#rkObgc_jB<8=MN@peITXJv(c|-'
    'tsklGG5BH~N@a<SbOm5(U1hW>`>+6y0q(OhqN8A{Lr>kS|>1-c7U1-'
    'C#Aqu?O5`d4V+u_utx=3;r>#cM+l&Z$ABsEHDE8>(|v|xD^#|Pov!G?G|nLf<LA^3Hf4Ugt{&@47UyJ#bdDWe4*)JI)yv~d&h>-'
    'tE173-Ggm~dm14lhM}R(n?W1F_~iJpNCxFP^V-'
    '#?xidsJuA_w}vuKofVANiz1NWu9dt@htuuv`NVr_A!my+eC=|kWB=Dv;p_1xv;$svy22Yv8v9~h!N215!B)~H@1|e=Xs)*E9p~4g'
    '9K)4rIm;Q)uWc1BG_3q|rT`xg1YkpF4NbCd#n!&A-'
    '~OL}*UkQG<?OrPIIFIQWmbZF<@{8}y?%yoW5cZS+x_toR!oj{K@WH8D{mdfM7Uv0U=7?^QU_m7P@k<eag2?4RvJp5WGfyXACG1Eo'
    ';W$cK-a*EeLaknGqseneHms9p>I+qcq|e%a<3vGXJI-'
    'u)`@)!u8+jk3Bh=>C<>>#JK=PRJKk*zVxRkS?)eeEJg&wXAIYmE(&uZuC4OD)jSD4KJmh#>=w-'
    '&WsS$X+APiZqDh%`2%KbqO4D!Xtll^hB*a`Qh2B55&7FQ?Q@OE<`s%}rm?PU!S>t?{56dSH|kCL&9*qb~~ufqJ6ZgM~C=cRG-'
    '`{^f(>SAAWJsz#iz_p1H2+%lSHf_ShKo!!XIah8jM8%C+ct!jC{%C95o@Qg6110a&_jbHk=PS7ZMf&}>;4l;XO7HhK#-'
    '|HIaCfE+UoQ{BlRce~87TI0R$@lDM(&gPcugz0zy9rUR@|Eri^HAFxH8s>a+ZfNS!U@sUeD1X-&uzeA!m2S;PSW#Tp#1kzH-Kio^'
    'E)%Jpk{|bjAC!PRI?n(kIhlS0Zg%U5-'
    'n%igKo*oT*T8Y%o5aYKNP{jCi^#3)hCy=1&a)4&<YCxDG`=I=N5eye{stpB~N)<6I8L>E1@1=;JIo<DRb-ZTI^DzII;X-'
    '%vfiOrNdt#-$;Cc(5o9huXN{I>+<v;&9aS&`55!BlH=z)9&u2-4$}Sm~wW%V}RVNVR)vRaabd~+e*1!p~wAMwej{u8+`jxj-'
    'xYMqqKnj<SI+m+jVYOTwniP&gu{7*RBfZ8&rNgoliLnp*_>mMfR@PRP6NapZ--n`|tjL+Ou0-'
    'LoGKt`BmQU;)@y4rf)~vhTvXNATG4>!kt1NOb=(gnQz1WqG0Sys)<{R;_>BZGG47V;N3<i#$+LQdSnz<<T&BnP%Yk;n(=Y76ZZ8q'
    'z(cLVZeh<dEf`FDcBsAuhjOjh#u!HUkHK2T_~QGs+oSPxWeE1S)Zy#^7rfrY`Bv(WcRM0D2cq$QcT_bZ@vb_R$Gd2YL>?YLUlWEy'
    'UEFYGs24u&PsR(5bCx^pnZHKbvwZ`7@a=jDZclYVX|@_?26LWm75sdmc)2|Z-|o-'
    'GmR{aS^6|j!qEM`jRbmhIL5xm?IW0MVZcoOW-F0w(o*&Aa8gY4)2P)1s#<g)#a-'
    'IGN`c4ssS~xu?2Y9}WIy_9S@xL)G5J$VaP`CO?{>=BgWAUymhINmU^_S`HXnFoMW&Zif0Nj}pg)8G@aJq*xUaa?|z3++R;}Q^VaA'
    'b_EMjaOi+JC{zG)mg|qn-3P+t(_&Ourt?#jtcE!Zb=;$`bn)=rK4)>_<Ef&$pytZxcrx>+FP=8$<AVOQ_^G{d{d8Zp=-'
    'AP3#rR_^+JyY-NNB(Uh~6l(VnL2I0f$PPDb&IMLk|$Gckbwk#eMd$J|ZU=j6jz6*W0PA-ghCs9_SafE)&u^v{AV}O*Sx7#D|VNV?'
    '1?}_D@#z?%Y#{1ndvJc+vB6ddN1IPH6mEqXa!h#EfeK_Cf<IV|2hKE+JTM_nbcbXn28#-'
    'Zn0R6@c;Wq{#O3Imv`Sb8*lRMt5v*7I-'
    '1wNl>jAPT=V?(|JhlX=@v$g8w3TG_H(SG+E8;=}LzwvsLuOH4fq2C#S4TZF4`+UD{?`g*0|Fd$%Un^(TTxCDa3pbc2`_!(S=v@n4'
    'ERNsCiRT{y3d{%)dsI5e=kXJQ^;jIL#**k-xH>lmRVNeZ;~Hc;-tVc4$D3N<(ga_cH5bYrW0_sfDDPo_JN>X-'
    'V*f_kvl2H24i~uNU}JCWXRL8ttba79u~zKKesdJ(dW4iOq5A}9<XiUlleI~Bv^*J4R;3UkP5M1unS{qHh~<fRyett<ma!g7>)`Q{'
    'INT%dkMKf0FZR2iTJ9@%WJD0EZVZ<k$gery-'
    ')s@{EX>Y@xjCHiP$90aEI^Y8CoImg$+;%i_?onsC;i4rc(o%&@_)YG7K#@e{3W05b^48Bf5<WHqi{oQoSj?;71xGHep>O})ZUIJT'
    '%YW2=h@vE$2Qf&FYD{!$(l4gUY$au;^~?U{?6n)i<9|oO|@Zvp%Wg?@#b&#>&XJz`v@esXfcK35M`-}JBxDh^;!w#Ozfi-'
    '%6Y{$QEyZpZXo3>LaV^-e1rV{OxiP{C-!FJ)dpX-IaqS13VuPsZ~vBd>COH&XdYuhp(kyBvI<+`R7lY1(JDeiIU7tlW2{4&7yb6C'
    ')E95}#N+d>dT0`&L|^)iP26;tEp+Cc$#}IjmU%=!vmDCvo9&T!yfzW{my0&1<I$?$@o;4tbw(;4a-'
    '1J5C6*)+i9`bK)4#blKODCgM&R*yU(^pU%I{*%<!Epu&w`V!1ErkJm+L|N*=Fih%GuY$*{quveJ(TJl)B;_W8O>C({XPOWo(NRK5'
    'sQs&McUdt+^uB7gBganl;P6@qB+Kz8s3GI?w(;GSpP{VUv4B?^M&f|Mf45Ce_ay|M1t!*_tNd=4JK$Dwc|GHZ#4xE$18?7Gjp~Sv'
    'NNcMri|oY--?#=?Pxw<yiwa=11W6(g@s{p~vghT6{R#2=@<8#i^lw_&_`MaDg-K&8FW-pTR|`z|Kx}uru9^E>22_y?6#t7tds@v5'
    '*MT>aeLR_4Tc>c*U`J#W^N)vf!Bfd^{T``UYY${erO}DvaZJj^Q<9gT=856NvG_c1)l@B`_|Kd8i+T*p!$RO<UxwLKBlCB1~$W92'
    '+M0@qfj!f4w=R8evk_1Rv&$O<|}y*9lt(_@Itehmk=V%nDL*>~vV#j=JFX1nPol>VNt+w6)LH&~6^d#I>>Eh_-'
    '0a!%Hva?d(*_+4Vv6eLUqnej~VJDU+{v)WM}m;aEiZ9T%p;<Osp#q{dX*kICU`tVq$}%H(j#8~d`<Cgn?9C;X^S$MbP!L@=VvYV>'
    'kfN_+Nze(sm+!x*EwFkhhLgMLN%spNP}%C*2>sl>_<2gIwD7?dsS*<?F!E^U&`zrpUuid1lKemKz@57y?OzPADWeKnZr<A?;tXKm'
    'S!6~_kR{izQ0)!iiru;A%@OS|-8dper3|C_tm_byl<Vt`xhr_GV{^;yowVA^Aj<;i?p921G@!4B+K6-'
    'EXss^N%HK?*`C*KJA!+c8F_DvV(Mfxb#C5#JNpjOgO7!qPA$rgN-Ecqq|dtjm%7)cy#iULTyU!u#?}T$#eUuCn0GdbaJ_D4bc?1v'
    'e&W@Q(i0mGOqEhjYwWn5VfQ*MLZ4_0JK#nz}syRI2;-%PjR5>~gMH+uaR+s%4t;W1RKZzNf~b=B8(ZV!xcpGgY3-Ggn-'
    '1=2W>PQd4=jeQ4!_PPWQ34J?(Hd2V}}rE-'
    '9GjjB5fLvdwhFz!rc|8KYA(*_+b4prddNFz}0ibwOEadVOrjt{oLU9Fb(Y)7gYT^VPusON*yydbR255bORQHXSQ!bTxy^fg{?59j'
    '>yqMh)S+|Gi>@9eN>bhA35t;x<YTWD6Hv*fcSENXPM{*EI4y-1{16}k}J37bNRqCgA6Oe!236@qW~Cfhlg1vUr-'
    'Q11rV<0cWOZ;L|JnQkafu^`sP3A-BlAkt#N@^-'
    'G0pW)Xn5t3{7Ip@$XD_rp5P#P|e4o9R}i(&CL#5!qkaYhopUM<0sr54FW`)n24#Q7%n@n4(ghJoHHv}bz+4{#^zcOGC3N^B~u%C_'
    'Lk`A(=fLm4`mOJw8Iu@ro}oQorjFT>3m42^L|3g_38RZZ~a<{13C(ki*KW&LTZztWzK%QhpzV#L9wKFIQPrkrW*yt$lzzwzc$U;G'
    'X~w#yygI1c4~g5at)V0*q73M0MHJXH8$C3t_lC1u(w{Q+^0H^QIao{7f(3UmnbM13DuEG!iJ7EF{nOFZWg9N^EXj|8vU!$nyr^ir'
    'UaQIGa)cRRLQv|aXt;1K56btby754$*VOo<{V6}r(E=}HuF>^&S57+lu}TN{O7U4vk3Zx)WJb-b`N(-(I-'
    '_#=|O@}Nx067|jLA@sG@(ROX7KfP3s<GnSE87-'
    '*TYQ>o$rmCm&oUy90?!xbDLHOT4o3e@;dA^%Fz#Btaxgp%sb69nJ^;f^A{_Xu)ip?}F+Kh?53QY7<Vp;%o0>^P|h!K<hRTx9tFv('
    'wy(LQQSqc6U<qce8*wqQq*23zREZtbka-d+amD%N6K7aex@)MI}?BR01-AkfK(Jw-'
    '|K{aGJZ6)tuP!o$9dJ6ihUR$(v_+$>nvS;Wp$@%~r=<NtIbgT8-V#{V60xOXJ#YHCZ~xd6dq%hbObe$_m>egc$dU-_F5$2=FLQNy'
    've27QAmXS6eihWG;yrsMsAEPSAU@L^xN#QS||crQ42%aif$KsG9Fjlh`|g(!@%GG_KceNQtMw6x3FJHchkx{186cO~G<sRq<9AqX'
    '?5usGcV37ik-rzfN8&Pdv&YJS?XM7-y975A5+w5biDY=__h_ExIk>8OC0LVQD@MzC6o^$o0eFgF$l2S($-'
    'zzFOc5JCh~#sV4ZxFN~Yh`C8FNOW_=!)5uXd@zkZQHpHSJGSH9fpk<HZH&RG2G&K7H{E^EI?x4!7^mUpIJ_!L$7}koZ}+CLZmD+g'
    '_}$)gUSE%X=wQ4!GX?|lyfLw!7y8FIQ+^!z_a69ssVifsID9ye!Tw64FH2ppD;rH|R|dzpp{cJ0v&FZBcR7|voA7>_vcKN2jEWn5'
    'ac53C8oShno1+*n6?~NTak4{IjUUc&9DS<CRv>`mS@UNl7H50mT6;gvCHkZzQ?NGK87r~_BtLZmef$BjV*gb=%DQW@y`vi2I;gO{'
    'P>VhMy{n5FJ9&JtSXXtp*oX~{&6j?7|6DCg>iD02GBy9{Cr$Q$CNF2QqvQY1arjeWzFv_mkf&FqG&d<y8Yq5FZJ<`9Hqt3ln_0B!'
    'jWxBC_O%Tg@nCQw4zvrdI?^GO@pmY8xA4cnU=t3u55?j3AvoAB7^jLNuq4d|ZuC3$c2AbiK?b-'
    'fu_n%d<*`P&*YBQ0HNtcntSjUkzB_?BuN~)YQ+zqyoI1QA=V}Q~45$MS&c|fxz#d*Yba2z6kg>2>L*It>v4>5A_O5DlbSK=X3q1s'
    '=5Ba+je|Kiu*}}Q3a>UWWep1dPPv*&{L=(wR`5ofiM<MIyi-'
    '4<r(I?LXEnUSoB|6M(?93Q>jGbrmL?fABaQs$YY>kVf>~bdJvuLvt=cXkCkEZfo4Omt)=5LHor(2-%)-'
    ')_F@Ps>MtRvgdmi2B$xokt9t268Ds@0>|SBp`cw>_*5=<V!?zAldF@9Ky_?)0s~^a$ZR8tiS~ALP!$Y*am&NxR>|&M$hp4L-'
    '3CD^IqS-=9V5RXCTSLavJrLvjqjjj?!lq9xuR&cz4u+?(~6=?TFBEYJ+^Pc)~_8-smQVi3Z4-'
    'GM%ukh3?tyRiNx^j{m{%Ndq)sx>Mu7vjs#T(k_<pwOn3-`>pW;Kb`^;Pb_<_I?%ZKblWFIRtm-'
    ')<a9i=mqT0JSRPRGB)W%ecs8FW5sdnSd9(>Vmw*4INz4z*or#3wSbEXOCkmTsS>4ibXZZ>8B=UEDQEt8Q0R{sj>Bx)xmzW5aI`1}'
    '$Gb=4csGF<9OLg}-RwBkJ+|spQ51#;e_wa?ANl>hlT!b!c$q#=tDpR!dpHi|S}KnhxZ-4i3-;$&IX4Wr(A*s-'
    'sgIB4JL5Rdj}Op8_p=&%yC$HF_H3w4yj#>^a~<lIbOR1%8aO|-'
    'SWEjTe2p(R2cY6wAI3H%_<E%uzWp+Xa+bvS$N_$Oz5EVeynBr?su7`AGu7~%22uPS%fE#hb*N9D<3O?o<%xFe=kZwDVVg>UqXX@7'
    '_T^G{+RC2zB5<WTz0{3q5B~0rPZycqn}*w4`=WKIN$%e{C)bFo>tpfdT7Ty2gD+PH;?tEusJhV$mqrC6oPOVga3i8j3Y?i#7kIXq'
    '_v%Ogk@>Im$JgrvQF(I;X4ZG3ofTZU^b5o{cu95~OtQDb;y@cmJ@2j2BEVpf@YfSMJzV)WFUGqg{ls&ST9mU)e0#nK71U8x52si2'
    'l+H!f=|Z``evDCzOF4osMvsAF--2tS@#V%~%3>itUnr9Ja`AiGm3<(NyUG4}CpZQhTH#nzOFQLA+uRx79!+F>2D6;`sC={--'
    'zejswx*+bpb9+$3~1<Kz`XWC&Zg6LPeSGGk*K^omg!i@2X|+74%&D)vabw?FmpUz402zT7_(YJd>bV8n-'
    'xf)97bDBXyKv9ku)vJ#5ZvgI+Ug8u_sM0_XpXMpv7#)bW7^_<9;W9xn6&1`#4}%30^K}gBO!?@p5WDUQWr!3xUab5|2itS52o4Zm'
    'm~b{JZ~iHPs&@BIN!7|LNbwWM}{M$NwvSvZoVGrhgR26GMzSWBv4E4OL}7cd^I44x{`H7~*ThIQI2OZw+;?3WIGr6uW5THydT0;;'
    '=j2f+3W%{gkb8vG;c>ZF`1Z%GnyB1Mg0@^F%%o9FWU6hRY;}-kDJuI5W}<=jVpvEMvm+vqEuxb{H<s4a0>w;W#&!m>-'
    'TC%cHQoBoM)rwS6fXxmG}YZ!7j78SVXD&U}E!g7bDh%UDD?uI8qEvQWx};DWVd5x(A?20WRDW23X-Ub6-'
    '!Wm)KVO+wYPrLvBKqf+p8eY-ajmqz#_LdaQ|;K5en^hA#Hi&ZR#d7mz4ezrw$hu)q^Idg?S<*Y2xzMf%Kj0(%b9kDRf5hJ{5w`>X'
    'wrM+rna>S%)C+a2z26AqexH+K2-4QdzzM!FkH&=oCi_-'
    '19!A}>n{>v$ItMKhtmV1VBmSME>#n4~ObJk&ChEDFsUHNPUWpNSfv=o(3s`+o9E@XetmmIy~cjY7g{r*^dINBL)W3|Yk&3U(@3&&'
    '%vybjL=$KYDY1N?DIGMWXdB|mjTcLV0OtLA1Eb&<TJBDM3ZUY%KhQ$sy*c~K<CFB}&H=7r<p{0LlJ7=??Ah{e&kAl9O<u7f50!r7'
    'mC9A(|hIA6qjptA2svEwlH#~dMNS;C$L$Y-oe+Q#GEv<7&wwl{uR&;fS`CF0(&G~6GaA@OKbCMHL@RCUlRL>zzdFa5i}>AnTk`-'
    '7Zq6O{X)dl=TIyHt*iu;OlUG%gl~$+h=)dPHDth6fg>dE<VcSnR9sLjPKc?HyuKMmZbmMf;Lrpl!3u*#RMEddivf=_hlJtU=Wy&i'
    'lullTVgQe7!dxcsPghF;~h6I3MtI0n>%Q<2mQ?u_jnl&w@zG?Y<Q1Kg!r{+6eKDyZBz%i*j~+u&<ntf{(WH(R|6ZEI6vGp0B~j8*'
    '?SMt&lOHuPg4&lDyEbHnu=x@r?@Q<J<kkl4n=ULz(C43Z5H<%R<gLrzcX*qA6!*Cs58_u9EUq`Iz^Aw3PF0HT~e(n4jm4K%Ewcsh'
    'fNG&{uSGMsl<t;(|Po6zYz&a8IO1*pM9RiIh+`Bm_F6PJj~<`8z4x9T83jObyW@nL6&V;LUxt&Mx;7OMjEIQS=vL40buomvW|;a#'
    'r<f11c#06^|Da3#H!pd}j{6JfQA*PT703K%#>86Ke<NxA#V&uLItd^|f>E3K@JPWRiO7*<5_woI*L%NPE`6U5~kKIhOZl;M<E*<`'
    'HALSmqUV`+9!~zCHXtZVT*qDvlR1U2KOaSMVC|&BcriwcNY>kkHH3awX*LyNvCYJQkGgU?rAjF+LM=rlCC(ayBssw+5wPH{%s~ZJ'
    'PMz-6*lYo>8n#s_Nk^_K{Iu`u=_MU;8}qzhZxo#X*jF>!awqc+{vI8f?a<Gz%67J77hG604(>7-'
    'Mt9lvsDHuWQ7TFvhy{f5h{~@(kKDFSUK$73bJ4_Lq=3@m=$3xwj_eOmI)XUH1cT?s_}#?EBLH$eAm6bl-pH)7>ihX}=uE$5Q%8VR'
    '{YrrT#8wds8*EvDI=m)SqPtzVn&9UU0*%mb|V)woVR+$Lk{lC9gW(t_0q!wDZe;SdXWhim;`jJ6@lk0DNTmZ|r%#39j=Sy=l(^?Q'
    '#}w_k+$&u1g!iIsafb^HG<-;eCGL+~j;-'
    '+`tnd20c!)A6h#p(64n6zFqD_KWjYm%%C1%AN)$a@|@|@shoF{2$p+q1nzH6L$s$>a!#juD)D4R4(nSgWm@tIzoX1OWjUuiVI<`&'
    '+8}tD?C+0<)MI>hbqu};j`x>KSg#fKdc9kU%d_g^=E6pl4Z%6Ry!vl!|EDdKjX8{MJaKbzQ~q9MKmTr(<o*?P{;(+pO@EU!&iS^C'
    '0qzP8`vukgwARi6EbyV4@AxnAVH2^1$Ha&2?1#njeZizuwQPfsGa*-dgp5_&vORJi9-'
    'Vz%bx5_Gbq++N*3m9!Q}S?gV6vQRVtv+cX|jFKgMpsvs_sJ0oD^sOM{zM#%h{AVUU~DAZJ1uyv$ChB4ub+Mm>%zrNm0(28s~<A{$'
    '_M{(_wCkFJ?wM!AotxzV6A`MSIrEMTzqI&Nz_of-QB$+B5^g>E~_eYD3kvNw_pQ1-'
    'I9A$DPui5_dNi<L(9l{@z&qTcjI)IKQDcuFg*35Y@%%hGxcX8oS?^WJh_5UCwMuN1PrVj1T8WQV!B^XG<U6vlnh}?1z{8+M%?e6A'
    'l!*;O)s?xVo}P^7q}{)C+eu^~IeXBXMC$2A*w7VE(SSxxPE@ZSRjOv&CB6Y+N22icp<W`i(J+&o0kS#hc?SXKXrdZ|Z@YYdhoe%x'
    'ru-IS`8qyb!F{;Uw!-=%qsu<Fv2aQ}ATpAl7FH?rp8cwxPJcU0^WoY#xMn$GYHPZ(gf&#P9$+pXc-'
    'S1$c3C9Ini7io4rNczthNn^PYZM_OT2rcth`73+xeq@0QPY%I>r%)!+qEpeOeyS}C;p6_Xg6GH;9G|mw(_B3aC#kjS$8}4oHOZ3N'
    '`ox^ZxL0decANP1$Q`}hF1NXM{#q||MY=0{IJq3;YHR$E9M<Xd`F4P+%ab{vF@6#3cHuc6mj@vysc6P|)O+9}*e~<lqk7IG4^}n~'
    'NKW@&di+5`yFgM2_WAFp%cA5IoUljY7?9DXcLQ5~{H!jTz#G@bN?7ft;6zMnZs@_XPK<;apD!!{$e-'
    'rP526$=jeVLh`f1_JWqme$2-ao!q{#*Ku5BtQ_f7vSxkGls}&WN_)eD_#9=^2bG?Y!}*C;+8tRxHV|;q%yJ+-~K{c-'
    'MekMTyv+CcdXuVrP~!HfOrXwjR&sTwpxBsk;xpUYv?$2`*R|TpJ6*9Od`vbAxKL4{OseU>a;s1?CCx{Cx3u|5}(IrooHV30P5JK{'
    ')5u@eKPOgoiT4dTuR-`KaMqyB1DU9$p+9hk0QN%ncKKybhS*R}*)ZWngU+4-'
    'Dscof+zejk#JZiE_Y_Xa_8etc}^BwQy=&9lYLN7mE_rn9b`J$17Q`1Fp@@#MOzB2&TU>HPVPU#`4$Zr{m%7!I<s;XUt>XIYELySA'
    '`d4tuZIhjW%A5Q)wFX@HL=UvJp5~fIUS)SP=XtEQ@oHYi<@t*1}Sz%j0Teap=#uH7^dw2KgdH?}*VM8pK#?;@SFq%1SrP_W5Tljd'
    '8%D@LKfSP583EF~;SXkzmo`PD8!q|La5hj>|)_zIhPl1pWz2VjMBcw+0UP_MrX=Kxb8L?Ct4_BSp?w5$lL$(L}6*{rodFwhF@Qy?'
    'NNx)`aQ4HL;j~n-}mic6Ibe#h!dL@wf9+=eue#vy~I7E|10XG*6CCE%u{=Z4vP&`!cjP7P8+Lvfmbj+A%-'
    'Gjs+4N`(U;^MuV5jBeA%l*ymD@Q}k2zWe6Wp|2rsq`?JkB(Ab9g!Hmf$XX3ejB=ykJcGYq=AX&=Q&T76r!38GP)$Zcl8^9Q*ol%K'
    'F9D_%FBXOyv4~BU;P7!;lZtZCLN0F||{_o!(<hwna>Z_<flm7ZdTg}R1CkIT4w8(wf$1-'
    '*w?d5=8)>`Q6t;g&zEyqX+KfMWMl(RDWja{feN+@f+&9yPyOM!7d3iv2B*wWpG%1aZmqp3T#<r=W9ff*Zfj5tzk!?}SroaXqS?d@'
    'hqFLC@M+;G01D?XNnV_j2|d>=L1=72HY4jAv_fJuH1@)^0SLoFN~9*mbqhoF=?erp30%Q10Y>hWN8DmJwBK$gZ4r7c|WVnqbD=bN'
    'yju^F55%_yyJ!kTpZzTul2S+R-dwlWnwy@IFm)}#o=g=%zi(#rjUug^`#FSJh^(v`g4giSemY-IYXyd`Gmy1<2Xob2O>JhK-'
    '4k`1WbmyZ*Jqv(TcS+0dJOa9E=f<LpF89Vd!c)B(X=Z5*y7AjF-'
    'P$1G&6OUKr&^~m*`lMReL0i5fPmjH=o$>WxV@%1jB8Wcwk^mKA)GG9){rq-e0Csi>#d^j)+o_W_vF#T|`{T-l0JPSNbs0MRx-'
    't$2Xp^?*8s#`_ZD7F~`eysunX#vh6E<Xte&e;78XWB#B;~A4up0GDTEyzqSk#^|z>R4rYwL$C_4U}oyro%29O~|c^Mh<S)596(db'
    '{9Ev4AVi^mO6)y2vpW>8Tz(&oO?#G8oGmnGmkiQLm~oBUtPYsN@`DJvn#8JKYf;j_7Z#jXs=*E9=|kOzcOzgmU(FaxU%-'
    'OP4aaFT>8YSN;R~y4&B8cXLvG8)K{WX@ZwyMUnpJ0sm8;gY0Y(p0mGoB(^pUt=!Qp1lt=2VO5qd`q&Iumrr|^?~ir$eX+5jKgZ1i'
    'OKmOo^-RY8EGzoE3tnh%>}nZ>%}v8m)+!P~W;52)U#q-'
    '03cFjmaemSFZf=sCv5yu<(A5dRT+YSW=_brcGhud`J)M(Y4eIYX^dDB%H)B~nCq%hgv9oz7wloRGR@QH4i%{%o6@dsV?dQl~ygoh'
    'z+wwIiYig9`Y{}K(m(n!sEc8T#R)e`QMqC{gfGeYXIM0oeTUX5WJuP|P0>;rT%-'
    'Gk`A~|rk((c_|LSJ%X7@|!Yj8C%3{fIA3Pr|eEUf7nSVi`haXw#cn@TR;OX6HD;remM92u5MJ4SkaI_(C0VXD-Ve;ezX9-'
    'Em={6^B}x<sPAj+fZjW)8Tn(D$We?MKs$nG~S!#)WV~c*?73QE4F3ULU}V2%A4qMw9p9^2O44$<srt^g3}#>k?rG*-'
    'gTAuc4+{8&oIi68oQgA<sRr)#s}l!tVq-s{Brd74|nv$jmduOA0g)^?4j-w9J-'
    '<}1VlM|*>BtHYjLcfFTU(dN9!P78{vU`ma|yI+SezbyrU2Mi}4iOy_NRp-uy^Bnjek@jJ2kxm@q4~8b2J*Of_OgiV@RzJU7jV3G^'
    'KjJ*-%l?t$^XT5Kx_LRrfQ>f=!CXvTIh-P1f6lOn7#K6^r+Ae#RBvJMIOI4zI$^uri`HO2;LFqXdU7-'
    'E#48Y6reOYpdpS&9DMM(k`B`mMZ07|wQyzWmFOq-Bo>CaicoAb$CjP~DWq+MoVO?h|Z(M)G(6U2^tuY*y~;zER>mS>>rlE;!f36?'
    '^KLF@bHp(a8^ob1iaz%F~UVF(Xt5s{`j$_eAWiXT=D{?$-'
    '+gaHlv5Cki;9ntLJCsKuI&cAx%iUk{w^Zp4M&PB`7wjAtt%v7fP9TiTg6)Z-'
    'ltN^}${(b1r)h7#?F&Wwwi(_Y58m~gp;J5Dxs#jyfc93>7la6^<uL%%T+pD#?n*&+i@ceCJRkp;&K4S2n?9u9P~!C9q}JSm$BobY'
    '76KaO`XNq$^`v&B|i?BhgzY{iMrW?UZRgmb-'
    '&c(E}B*T;t;jCGhA?}P}0qkMn%>OfB%X|0y!ob6_k*M8dH6pQm+C6DFlJZE(AH==8_5o@vy7!<9=NbzlOz6ai%=+68uINOtcc`ug'
    '9>tAn8#R>Y2G4xBP$C**bxi;-t9$p>niOYT1ufv^ib+8%NN4w(dzAVY-'
    '8E4VrRtsk|@G_!=HVIc5YmJP;<=$FcW&O_<>2YsPI3CT3MW(YB7L@^meN=e7&<|HB^T!HJlJoamPphnlfH*$e!-'
    '5kX^|&&|4_|hqqdDblP?Qy|e9c(U!Ig403Fij+u&-'
    'z@`w8A%Bc82_ruc=Rqg90_)Mp*2m)g?@=x8KNc62hScwU9JCM60jO1Xb`JnOY0PLCz2Ubx*Y1g9F)r)lmX$M+&_=EJ_Rm>HtRf=q'
    'ur>>NP9QGr!ml5mFlrKgi4+R`^{$NRMx;Qcz7#c%q#v}Z%Slp;Qp^W<0o?WnjXah|w94D?dI=am1azlGm8In<mxF;Gw2q^K18c$a'
    'vn(T8;|qHjJjz<}XC8jSGKVwA6r@t6jt+G_0S9EV+u&xU)cu_eibWwaUM+xT+H1E$8hLU&M^<Hktp(m@v78s>^?B~Ey~J{m`Q*bv'
    'US@2;}1y9v;05u_8)F;)@p-}DILybaQ6=#QyTm-2KZO@;l*N|Yz5u$y{(Q=AGR^e0Y?ion-P<9Tn+#{ry|C01PSYr@-'
    'IY1r4r6GjI|xGNPhp4;EYhQ|v6alWS+S6G*;1Dzx%uQ<Ng*UI0{oUil+HzrfgLJ_7{U__w!o=&XSPsH29#W>qlBY9)5_Gg=hI^$D'
    '$9#%GTN4U{|qjgm%@>U^2Bi1@9P(WSML|KFJlRv)Ro`M_0J#cN1vz@QDj~Q>aCgWI%52844#s;d9<Wd{Y*5>04%emB3iOX!yh2BP'
    '7r2Ggz&ylqA5!CIc)6~eZYA{6bSX>>-'
    'xgLd!#X8oXdZXBY$BRO6Z+a+_jSBp^CSw*S_7{E1=PN>Rp^sIz_nK_GvxMLa77*OTcc(Ev+nI_Mj2C<O>Cuq(Z~=8DZcW9_aelZl'
    'SkHFQPo%#1WqAZ{PYIIicY?J#_;DPAId%de)d>B5tk=o+s?G`x(wx<p8|Z))S$??QmcCHD1Im(Uj}ukcR#(dy(nuei@p6`Z&!KRw'
    'Bl<+RU~G^c-9=n#)1fzIsh1~HPqCMTfDYX_H;4G>F`mA1H^HsUxje{IRW;IEQ!(62^>v85vZBOG`|xPT2-'
    'WLp`F}duDx${BWXJ#gUnpXK_^ITlKa^y<{DVj@^oYy7-'
    '7^L!+lN%1Y9ESoox^dkbudN*TX3nk4lebG#f5IMxZW!s3+lK)_p>9)I>lgnika=uV0VgM?vY*geLaX?@Wpsg2ac}hBNE&#9=Jcj1'
    '@E^;<9M+zTsi*Pw0lMDn-'
    '0zz6uD{9gtn}kryfK6_3Sqd26}5{Y&)EDcXqf2bBMX2^dVxzejQ>TQZ<eZ4@Jf0QMfO7!lt_6@iaT1=cm1C*xt#5ek1LohZZhMH7'
    '0~=abrdpUNBC$KS6Me3cgrZ$(t#-c^^!6lbm4hb|&NM*ieMi#*PcsBa(5>*-'
    '1(Ge7X;AkI+lrSHaCIuKBbl6Z138@KWiqJW7Z5UIzTRh8`{oE!4F&(AIFo4*FZ)?oE^&yMhB$ly`Tm1@Cty<0$1UnsPRgbxU$}z%'
    'Og^@cvXW?vBz(-Y1doKFg`tlZH{0vuJ~O-l&!DsRyMC-rPZWyf_wjM;mx=<{xdwuWLeZcS<m#D3gU^Ut*>$%?ey7vEj{zNIaM*cp'
    't0V&bB<9BzSaPaetgu@(h06k%ShEpNjnrQqJbLcLoItkLCt4e>I=sSS#Lcj%GO_=xNiVi_MBg&ISw&b3!+cTW??LZR+KLep(Fn<N'
    'POv(!Ud!%C?HNwqxRbu(iHTuDRM({my!)m`5pEx!>fn9G1uUES&mua)u3$hNt7&fE3&qm`dH9hU?!kFpcL^aeHVweVIrU(!Q32xZ'
    'q0fIGk!9#Q7V8J$Y^zWYf~$iLH9vH|oVNCGk(sw(xs7-'
    'p6s!k2dGO;@=<tV0TV2IXCrgJ3s7*S67xZwm6u^cq&PYNwjfi8aUxFWBEfocYyschH<Ov&kD*}EOyZ67JGx2rx~z^*!6uqh>){Fy'
    'PQ3q<Inl;g2#f-'
    'c7ikBQO*u@c0~jFn~5BYH0qyZA03jsHAu9nWtvRCJ(**aN_{GjM8tdR5bt9^TC6wRU0pGq@|NTzzCQ~?<(1Krhvvz2H$0i?L0NOf'
    '=Y8qe&iG91WjoAI2RF42Z5U^r=;Mv|n<FGguHgL>yquzbg2U+%uM?a#?{_BR%IFZvnF<ra^oTMjaCTxcKA-80d!vmk%Z>S5q-'
    '?(`jl<?H!HA{)jHCWcq<yc$Ih5@2|F-uX&`}*}y3EY(o838Q-`QZJ(7Dw)x4PA>R?bL5C<i12lE^_Ik+X!1L>4(Gn+!5JBY^-'
    'Tf<Oe%*yAynV1Y6AIDi>@#<axu{;JyoW_QBQd+YPw*=L>eow|K*RozNo{r`VeRevC24E`7yL;B^iY<zop6pd>gp99!CS=w)#QgLB'
    '=Fyd8RJoCe6Z}%piO+@<wDK8iEIsC~QfoBVd&++WLeh%ZA3^j~rzb2k-'
    'jVF#Md3@$8@XI}6B$vYYTFB|4BtJ;@^^%CmjwTs;C<&i!v~#X;-?=_KWd5)gY4Q0s;@PoO;u+~-'
    ')b4#qr+JgDySlRy4>x+aAD)NQ&i84a`rWa3{CZX}YFvKE3DY8-Z1)Uz5PFjC!@&Br7xi&3$|sG1c$-'
    'dob+1r0dWLGzE5d@TL?_fi?0hKFH!@`0CrV4Uod5r92U|xx#!YieAhr!p#It>q@aeiCcvPQ{&*$gj@xnYjSyF&+2v6BJ65`+T2rZ'
    '@?#rzxj`63hcCrEKPMS(quGQLLea4OmGX$l-omSQjI^;3-E`X7pCBAZhEcYo*a?AGlc-'
    'SpFuu6ljaXc`j(l>gQ_Q29EB1iemrk01Jz-ZV-h;(J$^4nBqCLN&=9cAj+8$OJTzy)eTn;p@_vOlu;vWcql<*6V*bm-Fl)_sweJe'
    'f#AuH*UREfUlYc<NGTk@rTw53P<7lwo!O?wGz*+Rp8lmx_4a&pWUd0_m^YP@$NVZ>3&NIic>;RYxhU8R)kA)qtHRN!zaX<Pgh&`8'
    '2E(7@gL4+;3Vmd9_Aw|MuwpVDQu*(tfYDR*2)NcxjWM5ms#N11I{%Q_domeL^6Io*MlgMuS<w$Ox|2yl!o88O%nXAlN?~a%<lPon'
    'tyY40QcYi)q&pl`e<J~KGu&=LUvvezCAw(PpOXW%umrm6+UKu?U~={B{WVOQ*eQFS@wVM#Xg=rYAC?(+9nX6C4w(FipTt5cAU;YJ'
    '@G7oc=n!;XI!4WFYrvr*TDVeezDtw_LUyQlkBUDBwHw&^ly=Z#*_%}j52edE)S`#7{8bt<N5~cpGAT^`~GM$26{-'
    'hAg&Y|WMrQa&+e|rCmX|Qj$l3?Sv#@5bm7kCTs+)AnEGiPzQ4*)DfB1d4{fYpsn4!f2=}j#rg&q~@vDjGd~Xu<^-'
    'w%Jm5JPV6K1=`{H%0##>_i3S8oU-dB%AbiUhKgw~t8SoO<-'
    ';D3bL>xIQKtN6X`IaBvI`42#7P(yuClmB<ozM}KVqrjtAvsPIRL+#jVR&r4_=6wAc?O!KjN$@7I#`e&=7b<gXpqWM1n&-'
    'k~MpeW<TSkeV^s<Ti$qYtvDW+QiMF8WmWM(=6)$eNOc<Vh)r9Ulv8xeK;(H{_)u=#y$9nWcf9^zg<}NjR0I=6>MW|KhvWgRpbu*m'
    '{ryqfOkWEAxMTzh36^J8tCu#-'
    '5%ViErPXN%M9Ues`^!Fay84J_Ao#$We`_R|#$OtZgd3xj2@tXY#ea?Mow(O7nk>i>*2K$A#G*bbL6U`&fUlL`7UPbKd;^bT2d$&q'
    'B#oJlsQ$xuG%`10)zgw)v5KDd{{(_<XaImq+mFuI7Gf86SSfcs47P<_j^FMJf1vdVNt(Jp0vT;#UxH*@!Rpr{U8L4#DR#jn$`@$5'
    '2@(5++mmr%~Oe^YCfwMA8?n-2e5X%^rN-kbqB?G2d%Ce0L@dEz=yFXG@6>siZf4x+@<~uZ+dLxe~N9-=>uA;Tq-'
    '#J`)SGHJm%|litYoQ_sv||390FPl;!D>ih-2+*E$Xvj-&4dZ@^*j%Iq8gv-'
    'G=vWM3Yf9@^~!IOj0+{f;N<pR&zncvNNH9p@?JUfz%0Tgcx>3{h;CeJi{y)xrjd%aAM$z%sGU#VX=_2+&0^hy=)ug6zj#f(=%!sQ'
    'w~Zmq_b?~KJ)WP`FjrXMW`L6Vy0nHUBC|0p}Zuelf52qe!o=eTjN!cBE1*+xA3c102Y|5*#!adqKhD3XH_J2D1om1)QtpM@M6!^K'
    's_D49`$!m2*VoSKEyNvZHuM!-'
    'h;nr(y&x<mubA3?Y~CEoktAPaWK3p_jhU&%9{uNZ9)b4#Byna}&Zlj~jZ;l$@hAFadA`wLNZqa33ymSFh#V)Q+eh0LQ#a4mJg^QH'
    '&pb>WDQR^fC~Ai`A&{(tJT{5)ckDa9sSC^q9rGV`g!Y+mBoSkfEcn}Sca#Zh0BQeWz6t|eV%wMp<Dy-'
    '4w=v9JqD?xXtdVhg@FIsmt718|QxbZ;r!7cKBCiNXuBTqO4<;K5sQ_~OJs8f(l4wgKNYr=p2$M29#Kdy<(?A~_083cg2dEzR#YYO'
    'VO9f%)TO<q5*4+oSO%mGjnYCB8nGi1+GT+>hIeC^=Hd7CJj71b0>^;?w17v`tjtn|J!-!v${KoUP`5s_!mPQ2pfGfAz-'
    ';WHg3ZD1goXx94eadj;vMJJNA=f*hZ{X~Kgy!_YL$h(wK)%d<37AU@rhgQu5B$6P3;cI%4=YhAcUIvUd(m*i{tzJ~Ynq+FkynN2)'
    '<uZExN@a3^mJbcrI-'
    '_!)*i@jk~FXqoviZ_VAmkZ=r5h;a+Y)H0e_F!L<c@0q{8ysAhWjy}+)ChdK(Sc9a+wuED30!X+O}cs>=b09`F$$k<j>O~B!|>@Q8'
    'vpfzfBL)g6}U@t!d<c_?^1t#wOo#`mn-nq3LjPyRxv2)nHb+}vZAB49FLYM@Evje>6S#KlFq#(Mvfb~WN+sO;o}iDG(?NAuXiXu9'
    '~+7|vd^{;OXUBjzEhitD<tpcMo1AkBLV$e^D+3HVr+XbABP{U#==`uFyYE@jJZ4rgU%PC<U%fz8{!bQ!h`5N5zrSHQ5q!2%BUdkT'
    '9*j*A(H=kdDg|V1XD}gt{8}ys5`Qb_dvtVC8)hR8undw1gud&x<&=X8VwYSbO<QXKsnI>^&$tX4h?F_9<wV{Xdd5_^K3z|nEQ>{m'
    'ZauuVc0ri=4WW%XajJ)lE!8<zB}I^zp1z5!blZ9+hFG3A0Cjs_9{MM;Y!~%4=sHB{%U3j9-'
    'l13rSWoHo@u4~!ARDL`TB`e(gj=Rx$*nUmH1$82yv?bty6Spo20?_r&Dlrq?vdn!m(a*T+5eX8_6~HU9dn!*GUqR15qTC?8FfjZZ'
    '3|*cNhBLe1#16Hpbw?Sx!XACD;&0^M*!=Nu)z<iw_|F>2Q0g9_L1@aekB%cNPi0V%fI}_Fbf%eP8fhGe5w>HQ7z1Yqm|KHYy{%Z;'
    'lan=-#ouGR*c!5v`JA6>&e^D#jz9-'
    '`sa6iHSSeI6vNm8&xWFo=(H!e9{|99^dLMMPJh2>qxFKf1Wp&#^CXZ0(`J2n6G>Jit&u}#zeIgv)TCVBgg4HIf^MwxLAgjG`>EV<'
    'HT2QhjP32-Kjb}ZY;r_#U@;<GNSWnJcbcJr@7_)e2`7-'
    '9G<I#aI@Zqr;XXTy)qar<s_finRtDf9?kR>HYX13VL)ND2E{QN6w$m~6s@G+N(zHeNOM+k4+{njDne1bm9A|lPOw4YCxMIX$28I#'
    '(wGmP5Itf7{1C6vU|fVAjzH2Ohs5FO(%yU>@g>ri7f@c#>L`To4ToyI0ds#j0b6e_Kzd^jh*k&jF)XJstlX%Dq)H3_{#vM)nGuw!'
    '!!(-'
    '`yZd;&+tTf*GWq>rJkyapOWB(M{TfS0VN);cxLJ=ku9YKfw+q@gjWBL9!MNE7{aQ1mBlOU|VI|Hv(6_*igXw1eE$tNXtR+uFIzQO'
    '}R+=|WV$8BjG1o4EzI!0qXQXTVsuK6fc5WRm!TFI|+?r4J_8OD$4TAfpHgFq+U%!Hv_L2b~&C#N{G!Ts?QrzF<p!>o6e5An!Ibt<'
    '(w9WUBu0Ij)%~0U&`~Vyq5`>$z3Vhp`j5A{_aLZ+w<B(#Ji)^zH3HR}2kSH*n%6xs2p8MH+uv(8_R|VljUop)E3OqTSNO?H;`sES'
    'qJv0V%uLbZut-DA!ez4ArJ2Y3^X5SK4GY;vwkLLDeLU@0fa4q<27QpIqZ<z^q*4Xf1qa7zo6qrTj=}$VNiTO!1NRVPC?r%@Ux0eR'
    'sgBk^z2gz}$P>PR8KL3I0vxw$;OF$r&6Hj8LQY<J`&|EeY_tu0_*<Z)rA~{+oDDc~c5IkDrK?ZSTFkwxY6wBQbUS}26o%u)FM`QK'
    'Vw_NyalLf!7p?PzF2&YO&CtT--_eea(#4Av!QJ`m#0z1YK&#v{yoh2rmqW3fnQV>tIydT+I!oEA*CXNnER$+5ZDh}_e#?hVAapLV'
    '7oY*@XC-%(~uy+oQ@2<gdx_@-*cpO-qi^Hpm(7dq-'
    '$Jh48fmQj~w>%rWmSkc7rh#afm4qm>96$dj5%vs^CHpKNw`$V(xzKYX<#5l4MZ(co*ms6t(XXdr%dG_{AUjt7rUk~0Ru0o<D^#;-'
    '9FH-'
    '=w9O7pZzJZ1k&Q6M>1`|0VTn_;;D_RwG1c}?&x1+Ot~GV^COf9#&O+4wvK*nioltKuz_8f_{Z=D%>rIf1(nB}j0`*%?^hq=0c!C@'
    'zniEfuea8GUF`k_*b>f#3df+12qSwbHB3!G+-'
    'U=O_zdI6NH>T1Y9gENR#FE{gfG5<4PiVdr!UT@TEIg9nyU+aT()@ggAqr0pMWX$!a6H@+%Fii#w36|R=ILZ7jY}0Sl78oXcQo1W!'
    'T4~w6Q68$;hTM7`2Cr5TpVXatU-mn1uiUhOL3+&7}v%pAS={_UJ?<ur7HNjbx-zt@a5a#xW6F+pKtTvyOT+Hzsknt@|wJGoEaF2e'
    'l%V~X<n_iO3;wO&JU!y{YVtPJ`hLc^x<$k9#g$|c<7ao@b$rXd~-'
    'C0bT1p42B@%<^u!9Cgz^+)W~3V1`$i*1FT%sk3Hbe$fuz@kQ(Z{jZjHp3`=aoNrc^A<BU@3g!bcMmQ0%s#E=Pvvm-'
    '^ug(sS>uBK>l`hx`Bi>PRd;TkA%KS%$^AVYoRd8J8;)@&1^2)b<R9!7mW?b}{#x`|XKne7z@(+Lzw7IRa0QC*axsD2$8|V@66a`g'
    '=^+G?M!AN<Z%Z_WlMBKG_tCCkG-)ZboyT^WW@`#yz?h7j8n^fzenpZzyo51}jFzAv-'
    '%0MY(Cn%}hmZMi1m=Bp@dv5g9!qkP+uVe$O!Eq=X|UnZnd?6sNfG+wEDna&#Q_)Ob)+YDBlc55PX++2bX7xIMEMu4D@5(7E4;Mf`'
    'E%*{%>QyIGCxck7W){jPh9WWi<&3^a!rw_6Z2U*MT}XE5}IW{fo`Q16s@=i0fS*dL5%`c&)X<edr7E;e=K?n%Y^OEWRKc_3VC9aJ'
    'Xb)gs~;&Aqxs#Iqp==xT^(tDK0AGND>8g^cg>Wd6_8{QvV8`&n>pxEp73)%aD30dcw@>>X>xJEXVmEYx6ki5747)uN$@LbkT<RTM'
    'F3UtGW4M~%0ORCF!i?IOynA91Ch8aoR#Xc??RHtBFf^fE+}{jrbaWJ4bvb`_{_s6>r}{TMVjSggU}vLG6}r1!+gupz~Sn-gNtMlx'
    'WqLymyg#8?z9r~I_oOYhv*N5#&SpmGFZTY(Y>2%aD*wx_9agYsi*%ZpWku=|NI+a|`jp?Vw{s6zu=Ct0NS)q|B?{YT+$%6m7JrGc'
    'Iw9;m_DVZ^a8Im$J}F^LqD>@u`wF+Em^SeidtCh94!0SEeNsr)(|D%D^Qr9DRB+$<%MNUyp>*M&wYrlc!zqQ4GXv(z};SHst59_m'
    'B&Db(WPP%W}Ug0L`NjSndPx!xMIQF&G+DDkiV5{NS5^qDd>jt$b`0Hry?-'
    '=)P4YU5J_RTxNm?0BaP1*DrVDJ6L~Ovn4_0ND|Hi`CfGoBD&Wy+8=plbnxs=<uMe7PpU&#?ldPXw)=rv^F>#9z;Y&!x`d%Txo(@V'
    '}V9zgU;xLQXLGV#ZAw`prv~fr48v}X0)#Cg-'
    '0j*Vq!lVy8S!=yN5*KDapU9W8=7dF1O0yoE(Md?NPANxSiWN5$mqbLf(O1&@VB+fPw4}RgD?45hj?{+F>ZPl01&YyJKR#yK{muQ0'
    '}*Y?Rg%V-0kOVjd6o-'
    'FZBQJcSgQv+u`_ocI_Xm*&vQGeJ_bObjsq5P{x@M5TQbVCkP^s8e)PZLJN7ko?w7Hj&#Xz(t&fVSRbK)=%4+utvC#uN%yY|^2d61'
    'o?JBBry#`znro7DN({EhF~b~)F&Ys@`!H53!Z<DS14|$qi(!I}U5kW}`hLP6LCnMPzBtUM@f6Ze*?BLe>Oij35285Zbb**?5c54c'
    'U0~m^M;pa(l8v?09mxHFeK<ZA$5H}ti0m{c>66to-sh5iIhOg))d$i$2rOiISi}gH$*?Jj?PHa4AG%E`QuI@b_?g@D91>KheRa|a'
    '=ql%UD%1E^%g=u^pUh&uu4WqPy$+Hom1K{xy&xAdCD@)wHi}%1DvOBbF2P^!6hk0Es86*q5P3l&#1pPj{9>wKs$7IBx<Aq9x0d<5'
    'o$5<7$Hvyn$S^CMboLA}j;2a@|Ljd9dysU_EYd^Phl#oGV3ux@PQX}=@H>L!eI@0QM>028CE|X8So=(5eWexpi`99IHjvs+gkcJQ'
    'L^`baw0R<?^|C>4av&@`5~(RkxUjzpzx~Z}Jh{0XgUhlJ>JCSESOkS(NQjHZxx+K?<fFBSkBve|h#N+GC{pca+*=Wc$phTz_IG|b'
    'G&}-#rzi3?x5H_EEvEU?OuUwcYax!&LYZWOtcMYzM7kGCpnKv7wE(gg#ZelFC~iWe9)~l6a5g8%yDL$N3cciw|H^Oqul`_X6-'
    'eTYHw_D%uq|<QTIPo!Wpxj@7lc7Q)dbZ<!W1(Uql{3|Z|PV&a-1scaCb+oB@oKj0#WYJVj(*-'
    'oUkxLgDuRLcb0<tiI3DM5iXH&KdhNbvWXNDq%+9H$RK3Wbr-Vec~;QNFq=Z=gFRCzAVVQWI)&*J_M)^|6iQ#G`B*E4k#w$jnUuzX'
    'l&9nQ_>e<LC5{=Sa;&0xU{$giw}@v=X(C+6mZQWdgVtZd$7;Gl#NUy@^AICP#m1Hl%0QBZNiy!!^;D)D=W-'
    'OpQw7i8Bck&0`mlP4c|8TZyzZ)3wo>{cWNTnT#ZnA2GT##HtaRqjMT(uoefB+&`S2~E`Y=DfJYNE<TW`wC6(~VWkgy)4uUQIffE0'
    'byQts=PrD5%m!`~^UwiiR*U4q&Owx?3~zZBbta**Crs*@vFs-'
    'S+6asPCzO|w{ED1_@mlH(eG8ODXkkVo<?I6#bC)(@<{GHNSAhWurkT;|tUB0;RnhVxqoLM}JK6BZ7g&We-'
    '!tI@n}04no5c<<N<v|nFB9E(D@Cjw@32qsmMj5;?9Pw#F)N{<BCY)(Xkhao^=M^%v(ReenO$uG#hPBG#Qn-pcTKn$h2vGWO1WfBA'
    'y>0w<E0`(haL@bX+{JJEV7CE4*Gb5<R1jT3*<bw=QP9WVeR*P}e?iEUZO7Gt>j`Wk^3jc=UfbNMUqSty35Wk*0MCPA5-'
    '64zpoA%G-<?(ZVG|`&Z{@G>k`-'
    '@Opzit5muklm15)AiZNxv>=PV4M_EE6XluEUfYLt$^Q!$fwZdA$|#5u`&_k&Lglqi2X7>q%dqW>W~~gH*)h-'
    'h?O`yHRKz9!^}N=N>8A@)am|D)<?3Y(8aYh($;O5h@ZPk~k4TU}2P;LVC`@ep8#dXr2uv84@9-'
    'H1s<{F2wH&!x?CvjgZn@Y8IofEeKHxIpPS>G-jCp4EF7UowvpEXYn)D624Yz6_aOUqj9W<Ki{jgD@KY88q;nG+xH@;G6?T=NoD-o'
    'e<a<DrM&j0l5R;nYo@V!l5i$lf!zsG;$<LTo5{|<^RRMJnb`RXtQ;{48Q+`QRh}@Zn6LSC1hO-'
    'C#28@+;OEaUKi19ZGVY)G0KJEupT_GU7tUyNiv!^yuyV2bxG3!qvjo@k<){mn^SUR}IA`x=?akta)4O=vQ5Y&F`!bez%>1zQVrM^'
    'yu`@x2Wufd0E;*G)%HJ2^>x(EtG$CFor}s**ko2=*#AkM1W*GHfxKzr)&d?M3QE0muwmy~O#6@^;v2h+`GA%-'
    '!Ay5XHaQeV>j2~T$*ZlRET$X?jFRwtDCmb%)A;ZHXD2@eD;R*QS-ch6`6Gu#TcwBDyOU;<p$A%ewt@!CbDKIt8j<@^8VI%YVnd!v'
    '#tYC}?BfDm(5ydSzh}su{`uC<`OM5+%PR2q17TIRotkBFMehoChyn<|^bOUN5O?Zp>oy`cw=FDJhC2Y^M^EJ&|dRehMoA_-Le?2('
    'h#k$9z{O9DD_+Q;6j$K8wJjkzeBYnJQ|KP#VuZd&TAH?j6L4IS;&iuofICOUn#$O%++jbj_8!RxbA)XB*o=vtuHpzy;B$wG<(2a2'
    '_Xaku4vt+d9%CXu0KXEBfjdzEIV3tjSo$<`yxDw6zR&0q;kbXt|TWG<FY%})7OR+ymj(v%8(q9DM!h7OmIMPdx<5?sdgGJbuY{Er'
    'q+k?pp?4vQUFF}s|6!$=)0(&X_@f-^pvvmAS%C=z<xYXA|_hr~iV}CEj-'
    '<v34e**J)uH<WPwnT}rEYXNNlj5jcYSN*kB%j!G8Beo^(jH6=!kIiHmWGJ2JX(u$eQh}0OGR=(ismeVXH2G@%3yndNsr7oVPA?0H'
    'N^Krc}|?nGxItf?4iH`suu(ETfdv~Kb~vGjyMHoTBSIaYoqqiqnYwKogouI`Lf@Kk|a2u!Oo4)@pIYVOwgj4+O8on2o13k?2eQ2b'
    'H&b(-oW-=u`{AB^f6;oqy%+j(>GEX4)@YhJ4<jdNygV4F*(*u?`Wnp?+&tJLnPHNQIGe_Lvgg1hWn3U?ZC==(1-'
    'mA5;W%;(Uhg(dkXhv&~?5AyJDrhorQi8z}|7b#DUFmO7sY|;{3t!kjpf11T))<Y@v-'
    'Ms2Y_4l{OfwMn&V+iAs1vBj9m+C=7?&<v~G44?H+I9;xx+B;y>!GZzA6W>gp3P(x#(+doph$EE_!HTY(0IUd&agm-'
    'y9HV=wN;BW&<E)dW5Mqt+U30U{hEW{m-hHf3%W^Y-co<%$(d1hJ>3^k3Nt22A!%LQ3@v>*qc*XQE1`n>0#FUsruY+-'
    'KalV$nd(?cRUDs<wH^TgtR{A)bpd$g;of2!_jR;G@19iOn>gQe$O&sMZJy)*VlLJ?-'
    '#{BI%32QdvX=zTK%dBKq^9KN@fcs3ZeZN#(nFL|aV{ZU=zM50N7B{n})n?x{5R5&%d2U^Hpzp=UyjTCPe<3M&0>X?sW8f(XU6IW='
    'CUKgjuovI$h4>R5&eeF_#0xfx@gXJl3E?>AlU1;DwqE?5CaBgS}Zd8QhINA7D3l(TBU{Ip9w-T3W9)E}0{dkTJD?>$icTy_Ol-'
    'jX}Y^Y0=&w0{W&*%9-b3jW$5Ka}@xF7VDNe0}W7>k`fwP+-swB(UK$kG%r(A-d{Mssg7Ux%=_w-fJIxUn@Ui1YCr<#mqoZpjsN$8'
    '$L{8q-'
    'D`NK;~=M~)9CC*u_Hf${Kip%NDg7=i@kE74S7#oJ_mEh8KF_V{S*&(h;)PdP5K{IUhGwqg06DbP?ml1}an!1?kx{HolIw|fZhZsG'
    'M(@G_jG_@{G~I703AR;(B+6ZBNS7#vL3-'
    '~z>E?RJsc_aaM^Bgo+<svq;azOJVg?bG70KTXB+xlC=#%E@q^?Zu@ujNgYSuX=|F*GI?U9UAk@zugszdnx}_P~5)3SRb!MvRjYSn'
    '+p&qGa!_>qBgqGSZ&6*LML7iia=&^6n?Y9M)E8YRtK}sJkXh4h;)bG+Dwwqp$=GVZbW$8@RQpyxyXr{e#EnXkf333489;<e9<r-'
    'zuhz(-z?0*h5_*ql^alciFmf3cy@z$cAI#1#K*Hu#52+#Wdn^cuL_2Sc-FRfB%bV<j*s~{S=nfxBjCZjT<k4!b&esszd{puzdrP@'
    '@C@C4($J8{bxTdOJEH%xD6DM@dA8t02r75GFzv9jV{p9#GO`!Lw??7xR5}WdX5rAibr?rHvv%=pE%A)z3hgutl%zM7CD?IsU?iH$'
    '+=$ZaaAIU4^>YwD-;s&^#VRbYi*dC`iJ49*Mv?8z?D5%l2|tT&S(F-Y7y~e$I5^)a##{&c9v~6ml;90^KEEjdQ^~ex`$%U8%V-'
    '`IVTqgl-'
    ';4AY!h#Tjo9qp10Lg^_u=DR0M(a>b;TvQ#&ULap8ALvaF`L3Fb0Dhd`Bb|M^)$}e`J`;0Aj5o@81qPe%_Y<Yi+P^x9EK{V615?6O'
    'fv>z4&Os4=H+D9?3~5<l(vTQtfM+tlZ;wS<(NUgXFG-Z%yx8@h4QDg)$B}EtBA*47|G6X_QOn)-'
    'LsrR8Cm>Uti1Gl2F06U7V5Vs+CcA;p_XI{-'
    '^=LBbFQxqXHl7_P~NP5(`;0~uppAJ0jQ_)vG>lSvaoclj;sz<ra;tC{<ZEPER9lOy2+o{hqs+mct0x(yT{JEt7T=jNU$hM%ll(K<'
    '+s=^^atBx$>K48B9jgNG&cPa<1pZ({e4iGYKJW(5+34HuShGljdS8eT_pBQ3q#*zJCftVuxpZ&WS#@VGp#sP8;pl<xo~(UTXPgn9'
    '1KHpxD&0lPE6=+LARd=KHohg8eh)O!tL4&Tp1mUcgxI}N4k%Alo=%#a}iDQqwYqRJd5$kGYizU#IpfDp5<C`aas=EpOT96{VcdpN'
    '+_}L>((+WrrV^QmF%2(z2yGrzr-`Vyr+&+i+WCWU#>eA+A;2M$n!A=U6|A8MClGU>W;fREx9!3Y>Gr-b2@r+o~^;y%Y$C>Y>i-'
    '_sjJK|y%7vck^^gKPP^Gpix^!Hn#vP!t&jToDz|^<T92gjRHmZyN`a!2`n7Xcp1bq<==jbnqvATRRm62(9vR!&RvF*fO5r7ja$h('
    'yj;`Z6TPfb<Q9}II5wV?@>G@^;%on%(<#p@GuK2N?7lubu7{~8jq&OEx#1LZXnjwbAzdVw{Q85%o)9>icwhAHsrB}*waU?@mzH!3'
    ')32iLzSKfWemyXrr3gvT!m6_$i$}!USUSAn5QP_pHQ9@o<N3r|SyzDIA1s`~sec*L07s}8&EUNPgg;%=Tto&u$b+toVMZB*pEL|-'
    'B&7YSG=xS#km-'
    '>L=N`+89R##T$3optY!`qGBW6!QoUOa!w<65Qg9@bARuS+Z~1Lb|SGOqJTiKjEhta^TXLp(k|l#BY25wJNUNnUx76lO*5coWhhOi'
    '=0^u-a^hrFl=Qx4>=HA|q0R)F=yb5^M-@M<9db-'
    'g~?I;XBf^1|%w<cl$*k7|$Lr&cjDlDWuy5@_mRiB9xF+Sh(I8y^nb2(;MRtkvv;VJbRPz%p%CMm83W3+i+o08qQ`&a5P0k@>wE)e'
    'Tz+FGC|VG&i@~+6aRUh`Ofn(W*8-|JlpB`p^keq54%x)ECfS#yD{fv2o|4qpti}0+M^*b<rv}F6oKB&y*SSf-dl~at%G3MY9*c#d'
    '_2?4Fq7^WjHI!_=r<`CQ`q+>vge&j1z(f2E>em&W5^ask>eQI0<&FmY)@9>be<N+NWXs-'
    '$FtQ04cTgh93Qe@;y8<wrG5#1U+qh${-'
    'bN*H$C^oJ;9;!L5;?23Uh=s9CY18Xw3D6zGscE<jeEm_cTJBY$0xw?_G_)_>I12jlTCY9OLCsy}${2f1?jgzOd{5i#RXh`pW3btE'
    '>Khs_rLv*@g0*<aN^U^6@Z7>kBo!Y+Yq-'
    '%6VC5mi9&XqV3f$>c;YVkuQ&{@m>4cjINIpj`_k9xmvPSb!bR8BF&+}(Mk5sg;jYSj~kLYMyA?3l42t|V!}c@Tn;zE*%2S^?1*#+'
    'cUVl8jtG~%!|e#}aM+w3q0W#Fmou~@J;u|~HZ!#2#Ilr*s(!AH@)R}cje+0q85ZMxyf_!Pt5b1|YznrArY2GaX@wd6x_EYtcy^2A'
    '8ROX+GhYwFcqS!zW?AJRo>_5WavIqa8h(CH6WeD(b}{q0#=e!$v`afjYySez@`UrlBTFMCm2XD0&TH~u7IADrle2T~2`A<gw-'
    '%lh!bQy#l3X(~o^5746ZFP|_f`?l1`^L~FudRy>5arQ)#P9lPPC(>Asl@objS`3f+^0{sg+3DwSj>TbYjVUtytQw70cR{B5AuaK-'
    '#YGle9~_i`pfx2M|Q<($_^F6YdG2_+x2z$vxRCkaw4SEbA_&Yw^cE+@tgqin^`|{CO8XW@+R+6s}*Sf8BS_kDmKU+bJYSKc+I>W8'
    'mrhc-'
    'r=^^g<eTkK!`;3847*8RULKT&175E1eG#Umg<SH^q|)A;p!@JH_`I<O13SNM8Jwb>+d|$L>j9#FP2)cJRd!wF}om*%d<BIOMNf)4'
    'MoWS@^ZTgyFtY2npgBaRf-'
    '(*)tV^%FDwp1W}u*{G}fU(fgD>`1*#Gg_l+7FTJl0khP2bweQ(gs?QEq>T#+r46XCsI6A?Mw@I(tGscSDl~y!V*sx`U6<Y~AMv*>'
    'QZozK4x3|KMhH@Krm0Pi8hy@2KtT;N^ie2=qAX@*sZa)?Gel#z$`SGGW+^$OLIMP$W&&{ogU_7%B&zRmA#pT)BTXkHX=^4*95YJ{'
    '3&q$tGRyv^JJnM;bc{FFGNy$zZ&ZKMXC4Apv@{IW_s{GSD^BpBF{?~%q$fgBn!m#*k$g}#B&dzznC*m3h;~3-D0^-'
    '}e<HWOU1D9u9Z#<GgJX`7GnU(8}FL`ExW@<2cj<92OTR1YOggq}`8;amk^OJ7fBu2p(BKro)%JuK@=kC7>*+2aCIIqV2TjF<>;Xh'
    'N3KZVd&(ue+)cz^01gX0%35&Bok^tYC^EB;?f^XKBcdhai#5B*Q%%aHf8fBBaHsW?E?q!5c*{JQ(M`1ujKcW>$5-'
    'H$@Q^Zwoa&j<Piwut;i=L7u3=S2*Dq6_}7i!S)R?oXlr1xk1Rwbug9`}+mHBNoXiuDl-`-R-'
    'l|TE1SGi+gYM>}X6^@V&>iWcM?km7LE-tdD2wd_2>wHuLZ1jAu-'
    '5w5)JIS75`%=^40GpyuCTU!0efA)IelW0R15CSm7>|1r<1tAEPAE&dO?Q6D}e<izA1q0j4^ogMX@S0Ny-'
    '2^?z_<k`Y5&M}^42|O!m&OqUjOdRm>%({hmw$8`1;Rfict<aJ@OE0%$&BbsmJ{A6a*_m+koD=?yYnbPNt<;s#<%i=ZuS@_x;{QMV'
    'fPX)^SKI5{)1~?NWo1mqTX9P4PLN}Ks2YmVukeiY#<e$zX9r21tuk}_M>Eq5S%0$6mN}v8ZO550J+MDjiLJ3xj!iLA?o)V6oQ$2B'
    ')ye#{Rcim;caXfipD{mAKXaQ?dQ5UXn%78n*a^q8i3eRB^G`Xwb&Vn3`ArV*;^tuQ^g~YXv;$7>!p30lyd%M0L#Eyvx+%g-'
    'Jo6IIy!-C0@Q!I6;I(YAdJXH$Uc)M@S2j%V)lN5iiD%yQk#_Iu)-'
    'dnllcC<Fr#&6Bn!}z=Jr)IBU&n8M9AZDB3+%kMKSH<vGvwt7-_9Q|%06><V!U^Li0lu;bW-nVy~LZN3G%8&TfF^Ra=mf;qP%t2$9'
    'vb@tn(%ujPVlByd*EY>KSIQwAA1=Ep>Qxc{XpITjd>Z5PL_e#oltY$U96W@(w2qCDb{k-'
    '_Lf)yd%`2yCu=GfA}N4(f9pB;R=o{t_%NYIq7x-4~Jps0S^Z655<bhF3dX@iZRE-'
    'F{j0Y)t5uDltN3M1(6MLD7})0lCybe`g#MVelQ%4{Z3eR1jDk~fuJ!am}c8yoEeIoi7ssYO$^pviNgA}C~UkQg8`&Js`7#>{$KIS'
    '@#EirzrQX&6bFi&H#Wv-Fu^3lB&!0`E$r-'
    'bH8c|)7<j!1Nhjm6=ynyheqN8%vq^mX+IBdgpBD@T*?jiZq0r_9V^ENk?=hKVl=8FNCYxS@oy|YjDZ><N;FJHrGrqh^;JhKv;i_('
    'o9yn}|vn+PLy)19Jy+7%UWg~Vv%SP_?^j~+`T{iD*Na^g;VWpN_W54M2(WU(wv&xDOXO!-'
    '5UtBin@_;huW_y`wowdxg+FGWl(DygaunaIvb(Up}2`OEBA#T93)6r!s-ia<-*wSO5dAuj@$C2>k-w*u9$N4aYU#|%!`H-'
    'm=>433D>43>b@qj#yVt~5BI;iw)?!frHQT^v!pHQ~`quSDxBe7+cHTM3N_4fXzT6=#*e^Y<kf{=mQOiTYVrMPUAMm%7YUOZs*p8('
    '0YL32Ig!auvd@&A&K!Y+>g`1j-Af7ieN1(E{z3;'
)
MENU_LOGO = pg.image.frombytes(zlib.decompress(base64.b85decode(_MENU_LOGO_DATA)), (218, 98), "RGBA").convert_alpha()

# SMB3-inspired stage curtains, generated once in RAM.
def make_curtain(width, height):
    im = pg.Surface((width, height), pg.SRCALPHA)
    for x in range(width):
        fold = (1 + math.cos(x * math.tau / 13)) / 2
        color = (int(95 + 130 * fold), int(9 + 37 * fold), int(18 + 29 * fold))
        pg.draw.line(im, color, (x, 0), (x, height - 1))
    pg.draw.rect(im, (82, 13, 20), (0, 0, width, height), 2)
    return im

CURTAIN = make_curtain(W // 2, H)
CURTAIN_RIGHT = pg.transform.flip(CURTAIN, True, False)

def draw_stage_curtains(target, elapsed):
    # Open from the center with a cosine ease, leaving side drapes.
    u = max(0.0, min(1.0, (elapsed - 250) / 950))
    opened = math.floor((W // 2 - 9) * (1 - math.cos(math.pi * u)) / 2)
    target.blit(CURTAIN, (-opened, 0))
    target.blit(CURTAIN_RIGHT, (W // 2 + opened, 0))
    for x in range(0, W, 16):
        pg.draw.ellipse(target, (104, 15, 24), (x-2, -9, 20, 23))
        pg.draw.ellipse(target, (191, 30, 38), (x, -10, 16, 21))
        pg.draw.arc(target, (245, 180, 65), (x, -10, 16, 21), math.pi, math.tau, 1)
    for x in (0, W-9):
        pg.draw.rect(target, (219, 155, 48), (x, 112, 9, 3))

def draw_menu():
    s.fill((42, 19, 29))
    def center(label, y, size=16, color=(255, 245, 210)):
        im = pg.font.Font(None, size).render(label, False, color)
        s.blit(im, ((W - im.get_width()) // 2, y))
    rect((250, 208, 80), (9, 9, 238, 222))
    rect((64, 29, 39), (12, 12, 232, 216))
    s.blit(MENU_LOGO, (math.floor((W - MENU_LOGO.get_width()) / 2), 13))
    if menu_page == "home":
        for i, label in enumerate(menu_options):
            y = 112 + i * 13
            rect((255, 205, 65) if i == menu_index else (10, 30, 72), (25, y, 206, 13))
            rect((160, 45, 25) if i == menu_index else (42, 92, 155), (27, y + 1, 202, 11))
            center(label, y + 1, 14)
            if i == menu_index:
                s.blit(pg.transform.scale(mario,(11,11)), (31, y+1))
    elif menu_page == "world":
        center("WORLD SELECT", 115, 22)
        center(f"< WORLD {selected_world}-{selected_stage} >", 145, 22)
        center("LEFT / RIGHT: WORLD", 175, 13)
        center("UP / DOWN: STAGE", 190, 13)
    else:
        center("HOW TO PLAY", 115, 22)
        center("ARROWS: MOVE", 140)
        center("Z / SPACE: JUMP", 157)
        center("X: RUN / FIRE", 174)
        center("ESC: HOME / M: MUSIC", 191, 13)
    center(NINTENDO_CREDIT, 207, 12)
    center(CREDIT, 217, 12)

class MappedKeys:
    MAP = {pg.K_RIGHT: pg.K_d, pg.K_LEFT: pg.K_a, pg.K_x: pg.K_g,
           pg.K_z: pg.K_f, pg.K_SPACE: pg.K_w, pg.K_UP: pg.K_w,
           pg.K_LSHIFT: pg.K_LSHIFT, pg.K_DOWN: pg.K_s}
    def __init__(self, keys):
        self.keys = keys
    def __getitem__(self, k):
        if k in self.MAP:
            return self.keys[self.MAP[k]]
        return False

def link_players(a, b):
    a.coop = b.coop = True
    a.luigi = False
    b.luigi = True
    a.partner = b
    b.partner = a
    b.x = a.x + 18
    b.cam = a.cam

def coop_step(a, b, keys, jump, fire, j2, f2):
    # Re-link every frame: reset() rebinds these containers.
    for name in ('tiles', 'enemies', 'items', 'hazards'):
        setattr(b, name, getattr(a, name))
    a.active_cams = b.active_cams = [a.cam, b.cam]
    a.world_tick = a.state == 'play'
    b.world_tick = not a.world_tick
    a.update(keys, jump, fire)
    b.boss_hp = a.boss_hp
    b.update(MappedKeys(keys), j2, f2)
    a.boss_hp = b.boss_hp
    if a.state == 'play' and b.state == 'play':
        b.time = a.time
    elif b.state == 'play':
        a.time = b.time

def race_setup(level):
    a = Game()
    a.tiles.clear()
    a.enemies.clear()
    a.goal = 110 * 16
    a.level_w = 124
    for x in range(124):
        if x not in (32, 33, 65, 66, 92, 93):
            for y in (13, 14):
                a.tiles[x, y] = 'ground'
    for x in range(16, 108, 11):
        for j in range(1 + level % 2):
            a.tiles[x, 12 - j] = 'step'
    return a

# ===== Thunder-inspired 2D framework =====
class Component:
    def __init__(self):
        self.actor=None
        self.enabled=True
    def start(self):pass
    def fixed_update(self):pass

class Transform(Component):
    def __init__(self,x=0.,y=0.):
        super().__init__()
        self.x,self.y=float(x),float(y)
        self.rotation=0.
        self.sx=self.sy=1.
    def point(self,x,y):
        c=math.cos(self.rotation);sn=math.sin(self.rotation)
        return self.x+x*self.sx*c-y*self.sy*sn,self.y+x*self.sx*sn+y*self.sy*c

class Actor:
    def __init__(self,name):
        self.name=name
        self.enabled=True
        self.components=[]
        self.transform=self.add_component(Transform())
    def add_component(self,component):
        if component.actor is not None:raise ValueError('Component already attached')
        component.actor=self
        self.components.append(component)
        component.start()
        return component
    def component(self,kind):
        return next((c for c in self.components if isinstance(c,kind)),None)
    def fixed_update(self):
        if self.enabled:
            for c in self.components:
                if c.enabled:c.fixed_update()

class Camera(Component):
    """Native pixel-space orthographic camera."""
    def __init__(self,width=W,height=H):
        super().__init__()
        self.width,self.height=width,height
    def pixel_origin(self):return math.floor(self.actor.transform.x)
    def world_to_screen(self,x,y):
        return x-self.actor.transform.x,y-self.actor.transform.y
    @staticmethod
    def viewport(window_w,window_h,source_w,source_h):
        scale=min(window_w/source_w,window_h/source_h)
        w=max(1,math.floor(source_w*scale));h=max(1,math.floor(source_h*scale))
        return ((window_w-w)//2,(window_h-h)//2,w,h)

class NativeBehaviour(Component):
    """Binds an existing Boring Engine world to a scene actor."""
    def __init__(self,game):
        super().__init__();self.game=game
    def fixed_update(self):
        self.actor.transform.x=self.game.x
        self.actor.transform.y=self.game.y
        self.actor.enabled=self.game.state!='out'

class SpriteRender(Component):
    def __init__(self,game,camera):
        super().__init__();self.game=game;self.camera=camera
    def draw(self,target):
        global s
        saved=s;s=target
        try:
            self.camera.actor.transform.x=self.game.cam
            self.game.draw(self.camera)
        finally:s=saved

class Scene:
    def __init__(self,name):
        self.name=name;self.actors=[]
    def compose_actor(self,name,*components):
        actor=Actor(name)
        for c in components:actor.add_component(c)
        self.actors.append(actor)
        return actor
    def fixed_update(self):
        for actor in self.actors:actor.fixed_update()

class TitleScene(Scene):
    def __init__(self):
        super().__init__('Title')
        self.curtain_start = pg.time.get_ticks()
    def draw(self,target):
        global s
        old=s;s=target
        try:
            draw_menu()
            draw_stage_curtains(target, pg.time.get_ticks() - self.curtain_start)
        finally:s=old
    def soundtrack(self):return 'menu',False

class PlayScene(Scene):
    def __init__(self,mode='solo',world=1,stage=1,race_level=0):
        super().__init__('Course')
        self.mode=mode
        self.race_level=race_level
        self.boo=40.
        self.race_frames=0
        self.result=''
        self.g=None;self.g2=None
        self.reset(world,stage)
    def bind_actors(self):
        self.actors.clear();self.renderers=[]
        games=[self.g] if self.g2 is None else [self.g,self.g2]
        for i,game in enumerate(games):
            camera=self.compose_actor('Camera%d'%i,Camera()).component(Camera)
            actor=self.compose_actor('Mario' if i==0 else 'Luigi',NativeBehaviour(game),SpriteRender(game,camera))
            self.renderers.append(actor.component(SpriteRender))
        if self.mode=='boo':
            self.ghost=self.compose_actor('Boo')
            self.ghost.transform.x=self.boo;self.ghost.transform.y=155
    def reset(self,world=1,stage=1):
        self.g=race_setup(self.race_level) if self.mode=='boo' else Game()
        if self.mode!='boo':
            self.g.world=world;self.g.stage=stage;self.g.reset()
        self.g2=Game() if self.mode=='multi' else None
        if self.g2 is not None:
            self.g2.world=world;self.g2.stage=stage;self.g2.reset()
            link_players(self.g,self.g2)
        self.boo=40.;self.race_frames=0;self.result=''
        self.bind_actors()
    def step(self,keys,actions):
        jump,fire,j2,f2=actions
        if self.mode=='multi':
            coop_step(self.g,self.g2,keys,jump,fire,j2,f2)
        elif self.mode=='boo':
            if not self.result:
                self.g.update(keys,jump,fire)
                self.race_frames+=1
                self.boo+=1.65+self.race_level*.22
                self.ghost.transform.x=self.boo
                self.ghost.transform.y=155+8*math.sin(self.race_frames*.07)
                if self.g.state=='win':
                    self.result='MARIO WINS!'
                elif self.g.state in ('dead','out') or self.boo>=self.g.goal:
                    self.result='BOO WINS!'
        else:
            self.g.update(keys,jump,fire)
        self.fixed_update()
    def advance(self):
        if self.mode=='boo' and self.result:
            if self.result=='MARIO WINS!':self.race_level=min(3,self.race_level+1)
            self.reset()
        elif self.mode=='multi':
            if self.g.state in ('win','out') and self.g2.state in ('win','out'):
                if self.g.state==self.g2.state=='out':self.reset()
                else:
                    self.g.advance();self.g2.advance()
                    link_players(self.g,self.g2)
        elif self.g.state=='win':self.g.advance()
    def soundtrack(self):
        mg=self.g2 if self.mode=='multi' and self.g.state!='play' else self.g
        if mg.state=='play':return ('star' if mg.star else mg.theme),mg.time<100
        return None,False
    def draw_ghost(self,target):
        global s
        old=s;s=target
        try:
            bx=int(self.ghost.transform.x-self.g.cam)
            by=int(self.ghost.transform.y)
            pg.draw.circle(s,(245,245,255),(bx,by),9)
            pg.draw.polygon(s,(245,245,255),[(bx-6,by+4),(bx-12,by+9),(bx+3,by+7)])
            pg.draw.circle(s,(30,20,40),(bx+3,by-3),2)
            pg.draw.circle(s,(30,20,40),(bx+6,by-3),1)
            txt(f'BOO {self.race_level+1}  {self.race_frames/FPS:.1f}s',65,66)
            if self.result:
                rect((0,0,0),(30,88,196,44))
                txt(self.result,92,96)
                txt('ENTER: NEXT RACE / RETRY',55,113)
        finally:s=old


# ===== Boring! 1.x Engine: Course Editor =====
BUILDER_TITLE=f"{TITLE} - Level Editor"
EDITOR_W,EDITOR_H=640,360
EDITOR_TOP=72
EDITOR_COLS=EDITOR_W//T
COURSE_WIDTH=212
BUILDER_THEMES=('overworld','underground','water','sky','castle')
BUILDER_TOOLS=(
 ('ground','Ground'),('brick','Brick'),('?','Coin block'),('M','Mushroom'),
 ('star','Star'),('life','1-UP'),('step','Step'),('pipe','Pipe'),
 ('goomba','Goomba'),('koopa','Koopa'),('fish','Fish'),('bowser','Bowser'),
 ('spawn','Start'),('goal','Goal'),('erase','Erase'))
ENEMY_TOOLS=('goomba','koopa','fish','bowser')
class CourseBlueprint:
    """Immutable snapshots of a RAM-only editor course."""
    def __init__(self,template=False):
        self.width=COURSE_WIDTH;self.theme='overworld'
        self.tiles={(x,y):'ground' for x in range(self.width) for y in (13,14)}
        self.enemies={};self.spawn=(2,12);self.goal=28
        if template:self.copy_campaign()
    def copy_campaign(self):
        g=Game();g.world=selected_world;g.stage=selected_stage;g.reset()
        self.width=g.level_w;self.theme=g.theme;self.tiles=dict(g.tiles)
        self.enemies={(int(e[0]//T),int(e[1]//T)-1):e[5] for e in g.enemies if e[4] and (int(e[0]//T),int(e[1]//T)-1) not in self.tiles and 0<=int(e[1]//T)-1<15}
        self.spawn=(int(g.x//T),12);self.goal=int(g.goal//T)
    def snapshot(self):
        return (self.width,self.theme,dict(self.tiles),dict(self.enemies),self.spawn,self.goal)
    def restore(self,state):
        self.width,self.theme,tiles,enemies,self.spawn,self.goal=state
        self.tiles=dict(tiles);self.enemies=dict(enemies)
    def clone(self):
        q=CourseBlueprint.__new__(CourseBlueprint);q.restore(self.snapshot());return q

KENGINE_VERSION=1
KENGINE_BYTES_LIMIT=1_000_000
COURSE_TILE_TYPES={'ground','brick','?','M','star','life','step','pipeL','pipeR','used'}
def encode_course(course):
    return {'format':'KENGINE','version':KENGINE_VERSION,
        'width':course.width,'theme':course.theme,'spawn':list(course.spawn),'goal':course.goal,
        'tiles':[[x,y,k] for (x,y),k in sorted(course.tiles.items())],
        'enemies':[[x,y,k] for (x,y),k in sorted(course.enemies.items())]}
def decode_course(data):
    if type(data) is not dict or data.get('format')!='KENGINE' or type(data.get('version')) is not int or data['version']!=KENGINE_VERSION:
        raise ValueError('Not a supported KENGINE v1 course.')
    width=data.get('width')
    if type(width) is not int or not 16<=width<=512:raise ValueError('Invalid course width.')
    theme=data.get('theme')
    if theme not in BUILDER_THEMES:raise ValueError('Invalid course theme.')
    def cell(x,y):
        if type(x) is not int or type(y) is not int or not 0<=x<width or not 0<=y<15:
            raise ValueError('Invalid course coordinates.')
        return x,y
    raw=data.get('spawn')
    if type(raw) is not list or len(raw)!=2:raise ValueError('Invalid starting position.')
    spawn=cell(*raw)
    goal=data.get('goal')
    if type(goal) is not int or not 0<=goal<width:raise ValueError('Invalid goal.')
    def parse_list(name,allowed):
        raw=data.get(name)
        if type(raw) is not list or len(raw)>width*15:raise ValueError('Invalid '+name+'.')
        out={}
        for entry in raw:
            if type(entry) is not list or len(entry)!=3:raise ValueError('Invalid '+name+' entry.')
            x,y,k=entry;pt=cell(x,y)
            if type(k) is not str or k not in allowed or pt in out:raise ValueError('Unknown or duplicate '+name+' entry.')
            out[pt]=k
        return out
    tiles=parse_list('tiles',COURSE_TILE_TYPES);enemies=parse_list('enemies',set(ENEMY_TOOLS))
    if spawn in tiles or spawn in enemies or set(tiles)&set(enemies):
        raise ValueError('A tile or enemy overlaps another placed object.')
    q=CourseBlueprint.__new__(CourseBlueprint);q.restore((width,theme,tiles,enemies,spawn,goal))
    return q
def load_kengine(filename):
    p=Path(filename)
    if p.suffix.lower()!='.kengine':raise ValueError('Choose a .kengine course file.')
    # Bounded read; parsing JSON cannot execute Python code.
    with p.open('rb') as f:raw=f.read(KENGINE_BYTES_LIMIT+1)
    if len(raw)>KENGINE_BYTES_LIMIT:raise ValueError('Course exceeds 1 MB.')
    return decode_course(json.loads(raw.decode('utf-8')))
def save_kengine(course,filename,overwrite=False):
    p=Path(filename).expanduser()
    if p.suffix.lower()!='.kengine':p=p.with_name(p.name+'.kengine')
    # Verify both the schema and final data before replacing a user-selected file.
    data=encode_course(course);decode_course(data)
    raw=(json.dumps(data,ensure_ascii=True,separators=(',',':'))+'\n').encode('utf-8')
    if len(raw)>KENGINE_BYTES_LIMIT:raise ValueError('Course exceeds 1 MB.')
    # Write a complete sibling temporary file, then publish atomically.
    if p.exists() and not overwrite:raise FileExistsError('File already exists.')
    temp=None
    try:
        with tempfile.NamedTemporaryFile('wb',dir=str(p.parent),prefix='.'+p.name+'.',suffix='.tmp',delete=False) as f:
            temp=f.name;f.write(raw);f.flush();os.fsync(f.fileno())
        if not overwrite:
            # Hard-link creation is atomic and refuses to replace an existing file.
            os.link(temp,p);os.unlink(temp);temp=None
        else:
            os.replace(temp,p);temp=None
    finally:
        if temp is not None:
            try:os.unlink(temp)
            except OSError:pass
    return p

class BuilderGame(Game):
    def __init__(self,course):
        self.course=course.clone()
        super().__init__()
    def reset(self):
        super().reset()
        p=self.course
        self.tiles=dict(p.tiles);self.theme=p.theme
        self.level_w=p.width;self.goal=p.goal*T
        self.enemies=[]
        for (x,y),kind in p.enemies.items():
            speed=-.8 if kind=='fish' else -.4 if kind=='bowser' else -ENEMY_SPEED
            self.enemies.append([float(x*T),float((y+1)*T),speed,0.,True,kind])
        self.items=[];self.hazards=[];self.shots=[]
        self.x=float(p.spawn[0]*T+2);self.y=float((p.spawn[1]+1)*T-15)
        self.cam=max(0.,min(self.level_w*T-W,self.x-110))
        self.active_cams=[self.cam]
    def advance(self):self.reset()

class EditorPlayScene(PlayScene):
    def __init__(self,editor):
        Scene.__init__(self,'Builder playtest')
        self.editor=editor;self.mode='solo';self.g2=None
        self.g=BuilderGame(editor.course);self.bind_actors()
    def reset(self,world=1,stage=1):
        self.g=BuilderGame(self.editor.course);self.g2=None;self.bind_actors()
    def advance(self):self.reset()

class EditorScene(Scene):
    TOP_BUTTONS=(
       ('menu','MENU',0,50),('play','PLAY F5',52,65),
       ('save','SAVE AS',119,70),('open','OPEN',191,52),
       ('undo','UNDO',245,51),('redo','REDO',298,51),
       ('new','NEW',351,43),('template','COPY LVL',396,73),
       ('theme','THEME',471,65),('prev','<',538,42),('next','>',582,42))
    def __init__(self):
        super().__init__(BUILDER_TITLE)
        self.course=CourseBlueprint();self.undo_stack=[];self.redo_stack=[]
        self.scroll=0;self.tool='ground';self.drag=None;self.hover=None
        self.last_cell=None;self.status='Paint a course, place a goal, then press F5.'
        self.filename=None;self.saved_snapshot=None;self.prompt=None
        self.surface=pg.Surface((EDITOR_W,EDITOR_H))
        self.ui_font=pg.font.Font(None,18)
        self.ui_small=pg.font.Font(None,15)
    def soundtrack(self):return 'menu',False
    def remember(self):
        self.undo_stack.append(self.course.snapshot());self.undo_stack=self.undo_stack[-64:]
        self.redo_stack.clear()
    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.course.snapshot())
            self.course.restore(self.undo_stack.pop());self.status='Undo.'
            self.clamp_scroll()
    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.course.snapshot())
            self.course.restore(self.redo_stack.pop());self.status='Redo.'
            self.clamp_scroll()
    def clamp_scroll(self):
        self.scroll=max(0,min(self.scroll,max(0,self.course.width-EDITOR_COLS)))
    def pan(self,n):
        self.scroll+=n;self.clamp_scroll()
    def new(self,template=False):
        self.remember();self.course=CourseBlueprint(template)
        self.scroll=0;self.filename=None;self.saved_snapshot=None;self.status=('Campaign layout copied.' if template else 'New blank course.')
    def change_theme(self):
        self.remember();i=BUILDER_THEMES.index(self.course.theme)
        self.course.theme=BUILDER_THEMES[(i+1)%len(BUILDER_THEMES)]
        self.status='Theme: '+self.course.theme
    def pointer(self,position):
        x,y,w,h=Camera.viewport(*screen.get_size(),EDITOR_W,EDITOR_H)
        px,py=position
        if not (x<=px<x+w and y<=py<y+h):return None
        return (math.floor((px-x)*EDITOR_W/w),math.floor((py-y)*EDITOR_H/h))
    def cell_at(self,pos):
        if pos is None:return None
        x,y=pos
        if not (0<=x<EDITOR_W and EDITOR_TOP<=y<EDITOR_TOP+15*T):return None
        cell=(self.scroll+x//T,(y-EDITOR_TOP)//T)
        return cell if cell[0]<self.course.width else None
    def apply(self,cell,tool):
        if cell is None:return
        x,y=cell;p=self.course
        if not (0<=x<p.width and 0<=y<15):return
        if tool=='spawn':
            p.tiles.pop(cell,None);p.enemies.pop(cell,None);p.spawn=cell
        elif tool=='goal':
            p.goal=x
        elif tool=='erase':
            # Remove both halves when erasing a pipe.
            kind=p.tiles.pop(cell,None);p.enemies.pop(cell,None)
            if kind=='pipeL' and p.tiles.get((x+1,y))=='pipeR':p.tiles.pop((x+1,y))
            if kind=='pipeR' and p.tiles.get((x-1,y))=='pipeL':p.tiles.pop((x-1,y))
        elif tool=='pipe':
            if x+1>=p.width or p.spawn in (cell,(x+1,y)):return
            # Clear old pipe partners before installing a new pair.
            for pt in (cell,(x+1,y)):self.apply(pt,'erase')
            p.tiles[cell]='pipeL';p.tiles[x+1,y]='pipeR'
        elif tool in ENEMY_TOOLS:
            if cell==p.spawn:return
            self.apply(cell,'erase');p.enemies[cell]=tool
        else:
            if cell==p.spawn:return
            self.apply(cell,'erase');p.tiles[cell]=tool
        self.status=f'{dict(BUILDER_TOOLS).get(tool,tool)} at {x},{y}'
    def stroke(self,cell,tool):
        if cell is None:return
        # Fill skipped grid cells during fast drags, without adding extra undo entries.
        if self.last_cell is not None:
            a,b=self.last_cell;dx=cell[0]-a;dy=cell[1]-b;n=max(abs(dx),abs(dy),1)
            for j in range(1,n+1):
                self.apply((round(a+dx*j/n),round(b+dy*j/n)),tool)
        else:self.apply(cell,tool)
        self.last_cell=cell
    def play(self,engine):
        if self.course.goal<=self.course.spawn[0]:
            self.status='Place the goal to the right of the start.';return
        if self.course.spawn in self.course.tiles:
            self.status='Erase the block at the starting position.';return
        self.drag=None;self.last_cell=None
        engine.set_scene(EditorPlayScene(self))
    def dirty(self):
        return self.saved_snapshot is None or self.course.snapshot()!=self.saved_snapshot
    def save_path(self,path,overwrite=False):
        try:
            path=save_kengine(self.course,path,overwrite)
            self.filename=str(path);self.saved_snapshot=self.course.snapshot()
            self.status='Saved: '+path.name
            return True
        except (OSError,ValueError,TypeError) as ex:
            self.status='Save failed: '+str(ex)[:90];return False
    def open_path(self,path):
        try:q=load_kengine(path)
        except (OSError,ValueError,TypeError,UnicodeError,RecursionError) as ex:
            self.status='Open failed: '+str(ex)[:90];return False
        # Swap only after full validation; opening can be undone.
        self.remember();self.course=q;self.filename=str(path);self.saved_snapshot=self.course.snapshot()
        self.scroll=0;self.clamp_scroll();self.status='Opened: '+Path(path).name;return True
    def file_dialog(self,mode):
        self.drag=None;self.last_cell=None
        root=None
        try:
            import tkinter as tk
            from tkinter import filedialog
            root=tk.Tk();root.withdraw()
            try:root.attributes('-topmost',True)
            except tk.TclError:pass
            if mode=='save':
                name=filedialog.asksaveasfilename(parent=root,title=f'{ENGINE} - Save course as .kengine',
                    defaultextension='.kengine',initialfile=Path(self.filename).name if self.filename else 'my_course.kengine',
                    filetypes=[('KENGINE course','*.kengine')],confirmoverwrite=True)
            else:name=filedialog.askopenfilename(parent=root,title=f'{ENGINE} - Open .kengine course',
                    filetypes=[('KENGINE course','*.kengine')])
            if name:
                # Native save-as dialog explicitly confirms overwrite.
                (self.save_path(name,Path(name).suffix.lower()=='.kengine') if mode=='save' else self.open_path(name))
            else:self.status='File dialog cancelled.'
        except Exception:
            # Pygame-only fallback when Tk is absent or desktop dialogs fail.
            self.prompt={'mode':mode,'text':self.filename or ('my_course.kengine' if mode=='save' else ''),'confirm':False}
            pg.key.start_text_input()
        finally:
            if root is not None:
                try:root.destroy()
                except Exception:pass
    def handle_prompt(self,e):
        p=self.prompt
        if e.type==pg.TEXTINPUT:
            p['text']=(p['text']+e.text)[:1024];p['confirm']=False
        if e.type!=pg.KEYDOWN:return
        if e.key==pg.K_ESCAPE:
            self.prompt=None;pg.key.stop_text_input();self.status='File dialog cancelled.'
        elif e.key==pg.K_BACKSPACE:p['text']=p['text'][:-1];p['confirm']=False
        elif e.key==pg.K_a and getattr(e,'mod',0)&pg.KMOD_CTRL:p['text']='';p['confirm']=False
        elif e.key==pg.K_RETURN and p['text'].strip():
            filename=p['text'].strip()
            if p['mode']=='save':
                path=Path(filename).expanduser()
                if path.suffix.lower()!='.kengine':path=path.with_name(path.name+'.kengine')
                if path.exists() and not p['confirm']:
                    p['confirm']=True;return
                ok=self.save_path(path,p['confirm'])
            else:ok=self.open_path(filename)
            if ok:self.prompt=None;pg.key.stop_text_input()
    def button(self,key,engine):
        if key=='menu':engine.set_scene(TitleScene())
        elif key=='play':self.play(engine)
        elif key=='save':self.file_dialog('save')
        elif key=='open':self.file_dialog('open')
        elif key=='undo':self.undo()
        elif key=='redo':self.redo()
        elif key=='new':self.new()
        elif key=='template':self.new(True)
        elif key=='theme':self.change_theme()
        elif key=='prev':self.pan(-12)
        elif key=='next':self.pan(12)
    def handle(self,e,engine):
        global menu_page
        if self.prompt is not None:self.handle_prompt(e);return
        if e.type==pg.KEYDOWN:
            mod=getattr(e,'mod',0)
            if e.key==pg.K_ESCAPE:menu_page='home';engine.set_scene(TitleScene())
            elif e.key==pg.K_F5 or e.key==pg.K_RETURN:self.play(engine)
            elif e.key==pg.K_z and mod&pg.KMOD_CTRL:self.undo()
            elif e.key==pg.K_y and mod&pg.KMOD_CTRL:self.redo()
            elif e.key==pg.K_n and mod&pg.KMOD_CTRL:self.new()
            elif e.key==pg.K_s and mod&pg.KMOD_CTRL:self.file_dialog('save')
            elif e.key==pg.K_o and mod&pg.KMOD_CTRL:self.file_dialog('open')
            elif e.key==pg.K_LEFT:self.pan(-4)
            elif e.key==pg.K_RIGHT:self.pan(4)
            elif e.key==pg.K_PAGEUP:self.pan(-EDITOR_COLS)
            elif e.key==pg.K_PAGEDOWN:self.pan(EDITOR_COLS)
            elif e.key==pg.K_e:self.tool='erase'
            return
        if e.type==pg.MOUSEWHEEL:self.pan(-e.y*4+e.x*4);return
        if e.type==pg.MOUSEBUTTONUP:
            self.drag=None;self.last_cell=None;return
        if e.type not in (pg.MOUSEBUTTONDOWN,pg.MOUSEMOTION):return
        pos=self.pointer(e.pos);self.hover=pos
        if pos is None:
            self.last_cell=None;return
        x,y=pos
        if e.type==pg.MOUSEBUTTONDOWN:
            if e.button in (4,5):self.pan(-4 if e.button==4 else 4);return
            if e.button==1 and y<28:
                for key,_,bx,bw in self.TOP_BUTTONS:
                    if bx<=x<bx+bw:self.button(key,engine);return
            if e.button==1 and 28<=y<EDITOR_TOP:
                n=x//42
                if n<len(BUILDER_TOOLS):self.tool=BUILDER_TOOLS[n][0];self.status='Tool: '+BUILDER_TOOLS[n][1]
                return
            cell=self.cell_at(pos)
            if cell and e.button in (1,3):
                self.remember();self.last_cell=None
                self.drag='erase' if e.button==3 else self.tool
                self.stroke(cell,self.drag)
        elif self.drag:
            cell=self.cell_at(pos)
            if cell:self.stroke(cell,self.drag)
            else:self.last_cell=None
    def label(self,target,label,x,y,color=(245,248,232),small=False):
        target.blit((self.ui_small if small else self.ui_font).render(str(label),False,color),(x,y))
    def icon(self,tool):
        if tool=='goomba':return (FLASH_GOOMBAS_BLUE if self.course.theme=='underground' else FLASH_GOOMBAS)[0]
        if tool=='koopa':return koopa
        if tool=='fish':return flash_fish
        if tool=='bowser':return pg.transform.scale(flash_boss,(16,16))
        if tool=='spawn':return mario
        if tool in ('ground','brick','?','M','star','life','step','pipe'):
            return tile_art('pipeL' if tool=='pipe' else tool,self.course.theme)
        im=pg.Surface((16,16),pg.SRCALPHA)
        if tool=='erase':
            pg.draw.polygon(im,(248,93,104),[(2,10),(10,2),(15,7),(7,15)])
            pg.draw.line(im,(255,235,220),(7,5),(12,10),3)
        elif tool=='goal':
            pg.draw.rect(im,(246,245,215),(6,1,2,15))
            pg.draw.polygon(im,(255,230,78),[(8,2),(15,4),(8,8)])
        elif tool=='fish':
            pg.draw.ellipse(im,(236,82,31),(0,3,14,10));pg.draw.circle(im,(255,255,235),(4,6),2)
        elif tool=='bowser':
            pg.draw.ellipse(im,(31,154,67),(1,1,14,14));pg.draw.rect(im,(242,173,67),(0,7,10,7))
        return im
    def draw(self,target=None):
        t=self.surface
        t.fill((38,55,76))
        # Yellow/orange header and palette evoke a maker workstation.
        pg.draw.rect(t,(249,197,58),(0,0,EDITOR_W,28))
        for key,label,x,w in self.TOP_BUTTONS:
            color=(28,142,90) if key=='play' else (149,94,30)
            if key=='menu':color=(51,75,99)
            pg.draw.rect(t,color,(x+1,3,w-2,22),border_radius=5)
            self.label(t,label,x+5,7,small=True)
        pg.draw.rect(t,(255,220,79),(0,28,EDITOR_W,44))
        for i,(tool,label) in enumerate(BUILDER_TOOLS):
            x=i*42
            pg.draw.rect(t,(255,252,226) if tool==self.tool else (236,190,67),(x+1,30,40,40),border_radius=9)
            if tool==self.tool:pg.draw.rect(t,(236,92,28),(x+1,30,40,40),2,border_radius=5)
            im=self.icon(tool);t.blit(im,(x+13,32))
            short={'?':'Coin','M':'Power','goomba':'Goomba','bowser':'Boss'}.get(tool,label)
            self.label(t,short,x+3,53,(42,38,32),True)
        area=pg.Rect(0,EDITOR_TOP,EDITOR_W,15*T)
        t.blit(pg.transform.scale(BACKDROPS[self.course.theme],area.size),area.topleft)
        p=self.course
        for col in range(EDITOR_COLS):
            x=self.scroll+col
            for y in range(15):
                key=(x,y);pos=(col*T,EDITOR_TOP+y*T)
                if key in p.tiles:t.blit(tile_art(p.tiles[key],p.theme),pos)
                if key in p.enemies:
                    im=self.icon(p.enemies[key]);t.blit(im,(pos[0],pos[1]+16-im.get_height()))
        # Grid, start marker and goal marker are editor-only overlays.
        for x in range(0,EDITOR_W+1,T):pg.draw.line(t,(78,128,155),(x,EDITOR_TOP),(x,EDITOR_TOP+15*T),1)
        for y in range(EDITOR_TOP,EDITOR_TOP+15*T+1,T):pg.draw.line(t,(78,128,155),(0,y),(EDITOR_W,y),1)
        x,y=p.spawn;xx=(x-self.scroll)*T;yy=EDITOR_TOP+y*T
        if 0<=xx<EDITOR_W:
            t.blit(mario,(xx,yy));pg.draw.rect(t,(39,211,98),(xx,yy,T,T),2)
            self.label(t,'START',xx,yy-12,(239,255,219),True)
        gx=(p.goal-self.scroll)*T
        if 0<=gx<EDITOR_W:
            pg.draw.line(t,(255,231,73),(gx+8,EDITOR_TOP+16),(gx+8,EDITOR_TOP+15*T-1),3)
            self.label(t,'GOAL',gx+10,EDITOR_TOP+16,(255,243,117),True)
        hover=self.cell_at(self.hover)
        if hover:
            x,y=hover;pg.draw.rect(t,(255,245,100),((x-self.scroll)*T,EDITOR_TOP+y*T,T,T),2)
        # Minimap + current course statistics.
        bar_y=318
        pg.draw.rect(t,(17,34,52),(8,bar_y,624,10))
        for x in range(p.width):
            if any((x,y) in p.tiles for y in range(13,15)):
                xx=8+int(x*624/p.width);pg.draw.rect(t,(83,174,63),(xx,bar_y,3,10))
        xx=8+int(self.scroll*624/p.width);ww=max(1,int(EDITOR_COLS*624/p.width))
        pg.draw.rect(t,(255,236,127),(xx,bar_y,ww,10),2)
        self.label(t,f'{ENGINE} by {STUDIO} | {p.theme.upper()} | COL {self.scroll+1}-{min(p.width,self.scroll+EDITOR_COLS)} | '+('UNSAVED' if self.dirty() else 'SAVED'),8,332,small=True)
        self.label(t,'Original game: Nintendo',470,347,(255,218,100),True)
        status=self.status
        while self.ui_small.size(status)[0]>450:status=status[:-1]
        self.label(t,status,8,347,(220,234,242),True)
        if self.prompt:
            r=pg.Rect(46,113,548,120)
            pg.draw.rect(t,(25,40,56),r,border_radius=8)
            pg.draw.rect(t,(255,211,84),r,2,border_radius=8)
            self.label(t,(f'{ENGINE} - Save As .kengine' if self.prompt['mode']=='save' else f'{ENGINE} - Open .kengine'),58,125)
            pg.draw.rect(t,(238,244,246),(58,151,524,27),border_radius=4)
            self.label(t,self.prompt['text'][-76:],64,158,(32,43,52))
            self.label(t,('File exists! ENTER again to replace.' if self.prompt['confirm'] else 'Enter a path. ENTER to confirm | ESC to cancel | Ctrl+A clear'),58,187,(255,229,127),True)
            self.label(t,self.status[:94],58,206,(222,237,247),True)
        return t

class Module:
    name='Module'
    def __init__(self,engine):self.engine=engine
    def shutdown(self):pass

class InputSystem(Module):
    name='Input'
    def __init__(self,engine):
        super().__init__(engine);self.clear()
    def clear(self):self.edges=[False]*4
    def handle(self,event):
        global music_enabled,menu_index,menu_page,selected_world,selected_stage,HUD_STYLE
        e=event;engine=self.engine
        if e.type==pg.QUIT:engine.running=False;return
        if e.type==getattr(pg,'WINDOWFOCUSLOST',-1):
            self.clear()
            if isinstance(engine.scene,EditorScene):engine.scene.drag=None;engine.scene.last_cell=None
            return
        if isinstance(engine.scene,EditorScene):
            engine.scene.handle(e,engine);return
        if e.type!=pg.KEYDOWN:return
        key=e.key
        if key==pg.K_m:
            music_enabled=not music_enabled;return
        if key==pg.K_F2:
            HUD_STYLE='beta' if HUD_STYLE=='maker' else 'maker';return
        if isinstance(engine.scene,TitleScene):
            if key==pg.K_ESCAPE:
                if menu_page!='home':menu_page='home'
                else:engine.running=False
            elif menu_page=='home':
                if key==pg.K_UP:menu_index=(menu_index-1)%len(menu_options)
                elif key==pg.K_DOWN:menu_index=(menu_index+1)%len(menu_options)
                elif key==pg.K_RETURN:
                    if menu_index in (0,1,2):
                        engine.set_scene(PlayScene(('solo','multi','boo')[menu_index]))
                    elif menu_index==3:
                        if engine.editor is None:engine.editor=EditorScene()
                        engine.set_scene(engine.editor)
                    elif menu_index==4:menu_page='world'
                    elif menu_index==5:menu_page='help'
                    else:engine.running=False
            elif menu_page=='world':
                if key==pg.K_LEFT:selected_world=(selected_world-2)%8+1
                elif key==pg.K_RIGHT:selected_world=selected_world%8+1
                elif key==pg.K_UP:selected_stage=selected_stage%4+1
                elif key==pg.K_DOWN:selected_stage=(selected_stage-2)%4+1
                elif key==pg.K_RETURN:
                    engine.set_scene(PlayScene('solo',selected_world,selected_stage));menu_page='home'
            return
        if key==pg.K_ESCAPE:
            menu_page='home'
            engine.set_scene(engine.scene.editor if isinstance(engine.scene,EditorPlayScene) else TitleScene())
            return
        if key==pg.K_F5 and isinstance(engine.scene,EditorPlayScene):
            engine.set_scene(engine.scene.editor);return
        if key in (pg.K_z,pg.K_SPACE,pg.K_UP):self.edges[0]=True
        if key==pg.K_x:self.edges[1]=True
        if key in (pg.K_w,pg.K_f):self.edges[2]=True
        if key==pg.K_g:self.edges[3]=True
        if key==pg.K_RETURN:
            if isinstance(engine.scene,EditorPlayScene) and engine.scene.g.state=='win':
                engine.set_scene(engine.scene.editor)
            else:engine.scene.advance()
    def consume(self):
        r=tuple(self.edges);self.clear();return r

class PhysicsSystem(Module):
    name='Physics'
    def step(self,keys):
        scene=self.engine.scene
        if isinstance(scene,PlayScene):
            scene.step(keys,self.engine.get_system('Input').consume())
        else:self.engine.get_system('Input').clear()

class AudioSource(Component):
    def __init__(self):
        super().__init__()
        self.clip=None
    def play(self,clip,fast=False):
        self.clip=clip
        music(clip,fast)
    def stop(self):
        self.clip=None;music(None)

class AudioSystem(Module):
    """Optional RAM-only sound module using the supplied synthesizer."""
    name='Audio'
    def __init__(self,engine):
        super().__init__(engine)
        self.listener=Actor('Main audio listener')
        self.source=self.listener.add_component(AudioSource())
    def update(self):
        name,fast=self.engine.scene.soundtrack()
        self.source.play(name,fast)
    def shutdown(self):self.source.stop()

class RenderSystem(Module):
    name='Render'
    def __init__(self,engine):
        super().__init__(engine)
        self.left=pg.Surface((W,H))
        self.right=pg.Surface((W,H))
        self.canvas=pg.Surface((W*2,H))
    def draw(self,present=True):
        scene=self.engine.scene
        if isinstance(scene,TitleScene):
            scene.draw(self.left);out=self.left
        elif isinstance(scene,EditorScene):
            out=scene.draw()
        else:
            scene.renderers[0].draw(self.left)
            if scene.mode=='boo':scene.draw_ghost(self.left)
            if scene.mode=='multi':
                scene.renderers[1].draw(self.right)
                self.canvas.blit(self.left,(0,0));self.canvas.blit(self.right,(W,0))
                pg.draw.line(self.canvas,(255,255,255),(W,0),(W,H))
                out=self.canvas
            else:out=self.left
        if present:
            screen.fill((0,0,0));x,y,w,h=Camera.viewport(*screen.get_size(),*out.get_size())
            screen.blit(pg.transform.scale(out,(w,h)),(x,y));pg.display.flip()
        return out

class Engine:
    """Fixed-timestep module scheduler, based on Thunder's documented API model."""
    STEP=1/FPS
    def __init__(self,with_audio=True):
        self.running=True;self.scene=TitleScene();self.editor=None
        self.modules={};self.accumulator=0.;self.simulation_steps=0
        for module in (InputSystem,PhysicsSystem,RenderSystem):
            self.add_module(module(self))
        if with_audio:self.add_module(AudioSystem(self))
    def add_module(self,module):self.modules[module.name]=module
    def get_system(self,name):return self.modules.get(name)
    def set_scene(self,scene):
        self.scene=scene;self.get_system('Input').clear()
        pg.display.set_caption(BUILDER_TITLE if isinstance(scene,EditorScene) else TITLE)
    def advance(self,elapsed,keys):
        # Simulate fixed 60 Hz steps; cap long pauses to avoid a catch-up spiral.
        self.accumulator+=max(0.,min(.25,elapsed))
        count=0
        while self.accumulator+1e-10>=self.STEP:
            self.get_system('Physics').step(keys)
            self.accumulator-=self.STEP
            self.simulation_steps+=1;count+=1
        return count
    def run(self):
        try:
            while self.running:
                elapsed=clock.tick(FPS)/1000.
                for e in pg.event.get():self.get_system('Input').handle(e)
                if not self.running:break
                self.advance(elapsed,pg.key.get_pressed())
                audio=self.get_system('Audio')
                if audio:audio.update()
                self.get_system('Render').draw()
        finally:
            self.shutdown()
    def shutdown(self):
        for module in reversed(tuple(self.modules.values())):module.shutdown()
        pg.quit()

def selftest():
    """In-process smoke test, no game/resource files required."""
    class Keys:
        def __init__(self,*codes):self.codes=set(codes)
        def __getitem__(self,k):return k in self.codes
    e=Engine()
    try:
        assert FILES is False
        g=Game();g.tiles={(5,12):'pipeL',(6,12):'pipeR',(15,12):'pipeL',(16,12):'pipeR'}
        g.x=90.;g.y=177.;g.ground=True
        g.update(Keys(pg.K_DOWN),False,False)
        assert g.box().centerx==256 and g.box().bottom==192
        assert g.ground and g.vx==g.vy==0
        assert not g.try_pipe_warp(), 'Last pipe must not warp without an exit'

        assert MENU_LOGO.get_size() == (218, 98)
        assert MENU_LOGO.get_at((0, 0)).a < 255
        assert FLASH_GOOMBAS[0].get_size()==(16,13)
        assert pg.image.tobytes(FLASH_GOOMBAS[0],'RGBA') != pg.image.tobytes(FLASH_GOOMBAS_BLUE[0],'RGBA')
        assert all(im.get_size()==(16,16) for im in FLASH_OBJECTS.values())
        # Regression: falling onto a moving shell must stop it, not kill it.
        for direction in (-1, 1):
            g = Game()
            g.tiles.clear(); g.items.clear(); g.hazards.clear()
            g.theme = 'overworld'
            g.x, g.y = 100.0, 130.0
            g.vy = 3.0
            shell_enemy = [100.0 - direction * SHELL_SPEED, 160.0,
                           direction * SHELL_SPEED, 0.0, True, 'shell']
            g.enemies = [shell_enemy]
            g.update(Keys(), False, False)
            assert shell_enemy[2] == 0, 'Stomp must stop the moving shell'
            assert shell_enemy[4] is True, 'Moving shell must survive a stomp'
            assert g.vy == STOMP_BOUNCE and g.state == 'play', 'Player must bounce safely'
        assert e.get_system('Render').draw(False).get_size()==(W,H)
        e.set_scene(PlayScene('solo'))
        x=e.scene.g.x
        for _ in range(120):e.advance(1/120,Keys(pg.K_RIGHT))
        assert e.simulation_steps==60 and e.scene.g.x>x
        assert len(e.scene.actors)==2
        signatures=set()
        for world in range(1,9):
            for stage in range(1,5):
                e.set_scene(PlayScene('solo',world,stage))
                e.get_system('Render').draw(False)
                signatures.add((e.scene.g.theme,tuple(sorted(e.scene.g.tiles.items()))))
        assert len(signatures)==32
        e.set_scene(PlayScene('multi'))
        a,b=e.scene.g,e.scene.g2;ax,bx=a.x,b.x
        for _ in range(12):e.advance(1/60,Keys(pg.K_RIGHT))
        assert a.x>ax and b.x==bx
        ax,bx=a.x,b.x
        for _ in range(12):e.advance(1/60,Keys(pg.K_d))
        assert b.x>bx
        assert e.get_system('Render').draw(False).get_size()==(W*2,H)
        e.set_scene(PlayScene('boo'))
        e.advance(1/60,Keys())
        assert e.scene.boo>40 and e.scene.ghost.transform.x>40
        e.get_system('Render').draw(False)
        e.get_system('Audio').update()
        assert e.get_system('Audio').source.clip=='overworld'
        q=EditorScene();e.editor=q;e.set_scene(q)
        assert e.get_system('Render').draw(False).get_size()==(EDITOR_W,EDITOR_H)
        q.remember();q.apply((6,11),'?');q.apply((8,12),'goomba');q.apply((10,12),'pipe')
        assert q.course.tiles[(6,11)]=='?' and q.course.enemies[(8,12)]=='goomba'
        q.undo();assert (6,11) not in q.course.tiles and not q.course.enemies
        q.redo();assert q.course.tiles[(6,11)]=='?'
        snap=q.course.snapshot();q.play(e)
        assert isinstance(e.scene,EditorPlayScene)
        assert e.scene.g.tiles[(6,11)]=='?'
        e.scene.g.tiles[(6,11)]='used';e.scene.g.reset()
        assert e.scene.g.tiles[(6,11)]=='?' and q.course.snapshot()==snap
        e.get_system('Input').handle(pg.event.Event(pg.KEYDOWN,key=pg.K_ESCAPE))
        assert e.scene is q
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.kengine'
            assert q.save_path(path)
            assert load_kengine(path).snapshot()==q.course.snapshot()
            q.apply((30,10),'brick');assert q.dirty()
            assert q.open_path(path) and not q.dirty()
            bad=Path(tmp)/'invalid.kengine';bad.write_text('{"format":"KENGINE","version":99}')
            before=q.course.snapshot();assert not q.open_path(bad) and q.course.snapshot()==before
        return 'PASS: fixed 60 Hz, course renderer, co-op, editor, KENGINE roundtrip, invalid-file rejection and moving-shell stomp.'
    finally:e.shutdown()

if __name__=='__main__':
    if '--selftest' in sys.argv:print(selftest())
    else:Engine().run()
