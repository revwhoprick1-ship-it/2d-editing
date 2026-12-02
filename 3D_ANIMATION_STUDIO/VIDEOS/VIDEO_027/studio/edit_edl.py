"""VIDEO_027 EDL for PIPELINE/editing/edl_engine.py.

Style: 2dEDIT
- Top HUD row (hud3): REC / ROOM / ENTITY with red value-change flashes
- Mid-screen captions (style='2dedit', y=1240, RobotoCondensed-Bold, one red keyword per chunk, dialogue in quotes with red speaker label)
- Fast <3s choosegame card (ov_choice, 53.0-56.0s)
- Watermark @insidethemindlessvault (slightly transparent)
- Glitch / redflash beat accents synced to door slam, claw strike, aura surge, and jump scare!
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
            (0.24, 0.38, 'glitch'),
            (16.70, 16.92, 'glitch'),
            (29.68, 29.88, 'glitch'),
            (45.40, 45.85, 'redflash'),
            (45.85, 46.25, 'glitch'),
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
        'hide': [(45.40, 47.70)],  # Clear HUD during full-screen jump scare!
        'cols': [
            ([(0.0, 'REC')], [(0.0, '03:11:00'), (19.3, '03:11:19'), (38.4, '03:11:38'), (49.8, '03:11:50')]),
            ([(0.0, 'ROOM')], [
                (0.0, 'FOYER'), (8.7, 'HALLWAY'), (13.9, 'BASEMENT'),
                (19.3, 'DINING'), (40.0, 'CLOSET'), (49.8, 'FOYER'),
            ]),
            ([(0.0, 'ENTITY')], [
                (0.0, 'UPSTAIRS'), (8.7, 'CEILING'), (16.7, 'AT DOOR'),
                (21.5, 'BEHIND YOU'), (29.7, 'IN ROOM'), (44.7, 'INSIDE'), (50.8, 'LOCKED ON'),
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
            'SMASH THE WINDOW',
            'FLASH THE MIRROR',
            'RUN UPSTAIRS',
        ],
        'footer': 'COMMENT 1, 2 OR 3',
    },
    {
        'type': 'watermark',
        't0': 0.0,
        't1': DURATION,
        'text': '@insidethemindlessvault',
        'size': 34,
        'alpha': 0.42,
        'y': 278,
    },
]

CAPTIONS = {
    'timing': os.path.join(VIDEO, 'audio', 'narration', 'timing.json'),
    'offset': 0.0,
    'style': '2dedit',
    'y': 1240,
    'size': 74,
    'max_words': 4,
    'speakers': {'M01': 'YOU', 'D01': 'IT'},
    'emphasis': {
        'slammed', 'inside', 'never', 'broken', 'ceiling', 'plaster',
        'chained', 'claw', 'mirror', 'shoulder', 'oil', 'snaps',
        'six', 'furnace', 'broke', 'closet', 'silence', 'breathes',
        'tears', 'second', 'comment',
    },
}
