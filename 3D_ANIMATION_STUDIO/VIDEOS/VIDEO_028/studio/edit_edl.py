"""VIDEO_028 EDL for PIPELINE/editing/edl_engine.py.

Style: 2dEDIT (bright, detailed museum rooms + exact flashlight physics + straight arms)
- Top HUD row (hud3): REC / GALLERY / STATUES with red value-change flashes
- Mid-screen captions (style='2dedit', y=1240, RobotoCondensed-Bold, one red keyword per chunk, dialogue in quotes with red speaker label)
- Fast <3s choice card (53.0-56.0s)
- Watermark @insidethemindlessvault (slightly transparent)
- Glitch / redflash beat accents synced to statue turn, light blink, balcony drop, and jumpscare
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)

FPS = 30
DURATION = 56.0
AUDIO = os.path.join(VIDEO, 'audio', 'mix_master.wav')

SEGMENTS = [
    {
        't0': 0.0,
        't1': DURATION,
        'src': 'ALL',
        'map': [(0.0, 0.0), (DURATION, DURATION * FPS - 1)],
        'fx_t': [
            (0.00, 0.14, 'glitch'),
            (19.25, 19.45, 'glitch'),
            (31.15, 31.35, 'glitch'),
            (45.35, 45.75, 'redflash'),
            (45.75, 46.10, 'glitch'),
            (55.78, 56.00, 'redflash'),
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
        'hide': [(45.30, 47.65)],
        'cols': [
            ([(0.0, 'REC')], [(0.0, '02:14:00'), (19.2, '02:14:19'), (38.3, '02:14:38'), (49.8, '02:14:50')]),
            ([(0.0, 'ZONE')], [
                (0.0, 'GALLERY 4'), (8.6, 'PORTRAIT HALL'), (13.9, 'SECURITY'),
                (25.2, 'ROTUNDA'), (38.3, 'STORAGE'), (47.7, 'GALLERY 4'),
            ]),
            ([(0.0, 'STATUES')], [
                (0.0, '7 / 6'), (8.6, 'MOVING'), (19.2, 'BEHIND YOU'),
                (31.1, 'AWAKE'), (42.8, 'IN VENT'), (50.0, 'YOUR TURN'),
            ]),
        ],
    },
    {
        'type': 'choice',
        't0': 53.0,
        't1': 56.0,
        'y': 870,
        'stagger': 0.16,
        'header': 'WHAT DO YOU DO?',
        'options': [
            'SMASH THE GLASS',
            'CUT THE LIGHTS',
            'STARE BACK',
        ],
        'footer': 'COMMENT 1, 2 OR 3',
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
    'size': 74,
    'max_words': 4,
    'speakers': {'M01': 'YOU', 'D01': 'STATUE'},
    'emphasis': {
        'seven', 'six', 'never', 'footprints', 'blink', 'closer',
        'locked', 'four', 'chair', 'dust', 'moonlight', 'beside',
        'balcony', 'marble', 'blinked', 'bolt', 'silence', 'vent',
        'shatters', 'name', 'comment',
    },
}
