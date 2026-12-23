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


if __name__ == '__main__':
    generate(Path(sys.argv[1]))
