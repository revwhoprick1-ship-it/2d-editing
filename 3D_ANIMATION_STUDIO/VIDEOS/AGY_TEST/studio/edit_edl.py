"""AGY_TEST EDL for PIPELINE/editing/edl_engine.py.

Style: 2dEDIT
- Top HUD row (hud3): REC / FLOOR / DOORS with blinking REC dot and red value change flashes
- Mid-screen captions (style='2dedit', y=1240, RobotoCondensed-Bold, one red keyword per chunk, dialogue in quotes with red speaker label)
- Watermark @insidethemindlessvault (slightly transparent)
- Glitch / chroma / flash accents on beats
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)

FPS = 30
DURATION = 12.0
AUDIO = os.path.join(VIDEO, 'audio', 'mix_master.wav')

SEGMENTS = [
    {
        't0': 0.0,
        't1': DURATION,
        'src': 'ALL',
        'map': [(0.0, 0.0), (DURATION, DURATION * FPS - 1)],
        'fx_t': [
            (0.0, 0.16, 'glitch'),
            (6.20, 6.40, 'glitch'),
            (10.35, 10.65, 'glitch'),
            (11.65, 12.0, 'redflash'),
        ],
    }
]

OVERLAYS = [
    {
        'type': 'hud3',
        't0': 0.0,
        't1': DURATION,
        'y': 185,
        'rec': True,
        'cols': [
            ([(0.0, 'REC')], [(0.0, '00:13:04')]),
            ([(0.0, 'FLOOR')], [(0.0, '13'), (3.2, 'ERR'), (6.2, 'B-13'), (9.2, '13')]),
            ([(0.0, 'DOORS')], [(0.0, 'JAMMED'), (3.2, 'OPEN'), (6.2, 'LOCKED'), (9.2, 'INSIDE')]),
        ],
    },
    {
        'type': 'watermark',
        't0': 0.0,
        't1': DURATION,
        'text': '@insidethemindlessvault',
        'alpha': 0.40,
        'y': 1585,
    },
]

CAPTIONS = {
    'timing': os.path.join(VIDEO, 'audio', 'narration', 'timing.json'),
    'offset': 0.0,
    'style': '2dedit',
    'y': 1240,
    'size': 76,
    'max_words': 4,
    'speakers': {'M01': 'YOU'},
    # Exactly ONE red emphasis keyword per caption chunk
    'emphasis': {'stopped', 'thirteen', 'close', 'shut', 'inside'},
}
