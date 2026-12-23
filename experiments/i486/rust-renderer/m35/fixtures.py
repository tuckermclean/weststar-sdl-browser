"""Generate the frozen reading-mode checks and SVG benchmark."""
from pathlib import Path
import struct
import sys
import zlib


def png(path):
    def chunk(tag, body):
        return (struct.pack('>I', len(body)) + tag + body +
                struct.pack('>I', zlib.crc32(tag + body)))

    pixels = bytes([255, 0, 0, 0, 0, 255] * 2)
    path.write_bytes(
        b'\x89PNG\r\n\x1a\n' +
        chunk(b'IHDR', struct.pack('>IIBBBBB', 4, 2, 8, 2, 0, 0, 0)) +
        chunk(b'IDAT', zlib.compress((b'\0' + pixels) * 2)) +
        chunk(b'IEND', b'')
    )


def generate(directory):
    directory.mkdir(parents=True, exist_ok=True)
    png(directory / 'checker.png')
    (directory / 'reading.html').write_text('''<!doctype html><meta charset=utf-8>
    <style>
    body { margin:0 }
    .bar { position:absolute; left:0; height:10px; width:10em; background:#337755 }
    #default { top:0 }
    #absolute { top:20px; font-size:14px }
    #inherited { width:inherit; height:10px; background:#337755 }
    #fixed { top:40px; width:100px }
    #relative { top:60px; width:10rem }
    #reset { top:80px; font-size:initial }
    #art { position:absolute; left:0; top:100px; width:96px; height:32px }
    .image { position:absolute; top:100px }
    #native { left:132px }
    #html { left:154px }
    #em { left:196px; width:2em; height:16px }
    #mixed { left:248px; width:calc(1em + 8px); height:16px }
    #constrained { left:290px; width:64px; max-width:32px; height:16px }
    #relative-parent { left:348px; width:100px }
    #relative-parent img { display:block; width:50%; height:16px }
    #vector { left:415px }
    #text { position:absolute; top:140px; left:0; font-size:20px;
            font-weight:bold; font-style:italic; text-decoration:underline;
            color:#283582 }
    #mono { position:absolute; top:190px; left:0; font:italic bold 20px monospace;
            text-decoration:line-through; color:#643072 }
    </style>
    <div class=bar id=default></div>
    <div class=bar id=absolute><div id=inherited></div></div>
    <div class=bar id=fixed></div>
    <div class=bar id=relative></div>
    <div class=bar id=reset></div>
    <img id=art src=checker.png><img id=native class=image src=checker.png>
    <img id=html class=image width=24 height=16 src=checker.png>
    <img id=em class=image src=checker.png><img id=mixed class=image src=checker.png>
    <img id=constrained class=image src=checker.png>
    <div id=relative-parent class=image><img src=checker.png></div>
    <svg id=vector class=image width=24 height=16 viewBox="0 0 24 16">
      <rect width=24 height=16 fill="red"/>
    </svg>
    <div id=text>Bold italic and underlined</div>
    <div id=mono>Fixed width and struck</div>
    ''')
    header = '''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="288" viewBox="0 0 640 288">
    <defs>
      <clipPath id="clip"><path d="M20 20L605 4 628 234 530 270 5 261Z"/></clipPath>
      <linearGradient id="wash"><stop stop-color="#44bbcc"/><stop offset="1" stop-color="#224488"/></linearGradient>
    </defs>
    <rect width="640" height="288" fill="#f4ecd0"/>
    <g clip-path="url(#clip)">'''
    geometry = []
    for i in range(72):
        x, y = (i % 12) * 53 - 12, (i // 12) * 45 - 8
        geometry.append(
            f'<path d="M{x} {y} l54 7 33 34 -34 22 -49 -26 z '
            f'm25 16 l18 8 -15 13 z" fill="url(#wash)" fill-rule="evenodd" '
            f'stroke="#3a3648" stroke-width="1.5" fill-opacity=".87"/>')
    (directory / 'art.svg').write_text(header + '\n'.join(geometry) + '</g></svg>')
    (directory / 'svg.html').write_text('''<!doctype html>
    <meta charset=utf-8><style>body{margin:0} img{display:block}</style>
    <img width=640 height=288 src=art.svg><p>SVG benchmark</p>''')


def generate_breakpoints(directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'link.css').write_text('#linked { background:#337755 }')
    (directory / 'import.css').write_text('#imported { background:#337755 }')
    for name in ('red', 'blue'):
        (directory / f'{name}.svg').write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="16">'
            f'<rect width="48" height="16" fill="{name}"/></svg>')
    viewport_ids = ('width', 'height', 'range', 'em', 'calc', 'viewport-units',
                    'linked', 'imported', 'media-style', 'aspect', 'resolution')
    container_ids = ('inline', 'block', 'container-range',
                     'container-units', 'container-vw', 'container-aspect')
    viewport_rows = ''.join(f'<div class="query-probe" id="{name}"></div>' for name in viewport_ids)
    container_rows = ''.join(f'<div class="query-probe" id="{name}"></div>' for name in container_ids)
    (directory / 'breakpoints.html').write_text('''<!doctype html>
    <meta charset=utf-8>
    <link rel="stylesheet" href="link.css" media="(max-width:650px)">
    <style>
    @import url("import.css") (max-height:350px);
    body { margin:0 }
    #viewport, #card, picture { position:absolute; top:0; left:0 }
    #card { left:50vw; width:50vw; height:34.56vh; container:card / size }
    picture { top:205px }
    .query-probe {
        height:12px; width:100px; background:#94394b;
    }
    @media (max-width:650px) { #width { background:#337755 } }
    @media (max-height:350px) { #height { background:#337755 } }
    @media (575px < width < 690px) { #range { background:#337755 } }
    @media (max-width:42em) { #em { background:#337755 } }
    @media (max-width:calc(50vw + 330px)) { #calc { background:#337755 } }
    @media (max-width:calc(50vw + 250px)) { #viewport-units { background:#337755 } }
    @media (min-aspect-ratio:3/2) { #aspect { background:#337755 } }
    @media (resolution:1dppx) { #resolution { background:#337755 } }
    #viewport > #viewport-units { width:20vw }
    @container card (max-inline-size:350px) { #inline { background:#337755 } }
    @container card (max-block-size:130px) { #block { background:#337755 } }
    @container card (290px <= width <= 335px) { #container-range { background:#337755 } }
    @container card (max-width:calc(50cqw + 150px)) { #container-units { background:#337755 } }
    @container card (max-width:calc(20vw + 170px)) { #container-vw { background:#337755 } }
    @container card (min-aspect-ratio:2/1) { #container-aspect { background:#337755 } }
    </style>
    <style media="(max-width:650px)">
      #media-style { background:#337755 }
    </style>
    ''' + f'<div id="viewport">{viewport_rows}</div><div id="card">{container_rows}</div>' +
    '''<picture>
      <source media="(max-width:650px)" srcset="red.svg">
      <img width="48" height="16" src="blue.svg">
    </picture>''')


if __name__ == '__main__':
    generate(Path(sys.argv[1]))
