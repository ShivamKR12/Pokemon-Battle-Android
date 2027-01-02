# main.py

"""
Pokemon Battle Arena for Android (pygame-ce):
- Unique sunlit sky arena Main Menu (live animated monsters!)
- Settings screen (Sound ON/OFF, Rounds to Win 3/5/7) persisted locally
- Pause / Main Menu / Quit lifecycle + Android AudioManager focus/ducking
"""

from settings import *
from support import *
from timer import Timer
from monster import *
from random import choice
from ui import *
from attack import AttackAnimationSprite
from android_lifecycle import (
    LifecycleManager, is_back_event, is_edge_touch, open_url,
    get_safe_insets, enable_android_cutout_mode,
)
import json
import os
import sys


class Game:
    def __init__(self):
        pygame.init()
        _info = pygame.display.Info()
        _pw = _info.current_w if _info.current_w > 0 else 2340
        _ph = _info.current_h if _info.current_h > 0 else 1080
        self._full_h = WINDOW_HEIGHT
        self._full_w = max(WINDOW_WIDTH, int(round(WINDOW_HEIGHT * (_pw / max(1.0, float(_ph)))))) if _pw >= _ph else WINDOW_WIDTH
        self._window_surf = pygame.display.set_mode((self._full_w, self._full_h), pygame.SCALED | pygame.FULLSCREEN)
        enable_android_cutout_mode()

        self.settings_path = os.path.join(os.path.expanduser("~"), ".pokemon_battle_settings.json")
        self.settings = self._load_settings()
        self.win_condition = self.settings['rounds']

        self._configure_display_surface()
        self._paint_outer_wings()
        self.clock = pygame.time.Clock()
        self.running = True

        self.import_assets()
        self._raw_bg_orig = self.bg_surfs['bg'].copy()
        self._rebuild_bg_and_washes()
        # Replace anti-aliased floor.png with a crisp drawn ellipse (zero pink rim + <0.1ms RLE blit!)
        fw, fh = self.bg_surfs['floor'].get_size()
        floor_ck = pygame.Surface((fw, fh)).convert()
        floor_ck.fill((254, 0, 253))
        floor_ck.set_colorkey((254, 0, 253), pygame.RLEACCEL)
        pygame.draw.ellipse(floor_ck, (255, 255, 255), (0, 0, fw, fh))
        self.bg_surfs['floor'] = floor_ck
        self.simple_surfs = {k: to_fast_colorkey(v) for k, v in self.simple_surfs.items()}
        self.player_active = True
        self.state = 'menu'  # 'menu', 'settings', 'battle', 'paused', 'victory', 'game_over'
        self._settings_return = 'menu'
        self.opponent_kills = 0
        self._menu_buttons = {}
        self._menu_btn_cache = {}
        self._pressed_pos = None
        self._social_icons = {}
        for _k in ('itch', 'github'):
            try:
                _s = pygame.image.load(resource_path(os.path.join('images', 'social', f'{_k}.png'))).convert_alpha()
                self._social_icons[_k] = pygame.transform.smoothscale(_s, (68, 68))
            except Exception:
                pass
        self._menu_fonts = {
            'title': pygame.font.Font(None, 86),
            'sub': pygame.font.Font(None, 32),
            'btn': pygame.font.Font(None, 42),
            'small': pygame.font.Font(None, 28),
            'gameover': pygame.font.Font(None, 132),
        }
        # Crisp coral-red title with white highlight (NO gold, NO dark navy!)
        self._title_white = self._menu_fonts['title'].render("POKEMON BATTLE", True, (255, 255, 255))
        self._title_surf = self._menu_fonts['title'].render("POKEMON BATTLE", True, (224, 78, 70))
        self._settings_title_surf = self._menu_fonts['title'].render("SETTINGS", True, (36, 86, 128))
        self._paused_title_surf = self._menu_fonts['title'].render("PAUSED", True, (36, 86, 128))
        self._sub_cache = {}
        self._gameover_surfs = {
            'victory': self._menu_fonts['gameover'].render('VICTORY!', True, (52, 168, 92)),
            'game_over': self._menu_fonts['gameover'].render('GAME OVER', True, (224, 78, 70)),
        }
        self._pause_pill_rect = pygame.Rect(24 + self._safe_insets[0], 22 + self._safe_insets[1], 92, 44)
        self._pause_pill_surf = pygame.Surface((92, 44)).convert()
        self._pause_pill_surf.fill((254, 0, 253))
        self._pause_pill_surf.set_colorkey((254, 0, 253), pygame.RLEACCEL)
        pygame.draw.rect(self._pause_pill_surf, (250, 254, 255), (0, 0, 92, 44), 0, 22)
        pygame.draw.rect(self._pause_pill_surf, (74, 148, 198), (0, 0, 92, 44), 3, 22)
        ptxt = self._menu_fonts['small'].render("PAUSE", True, (34, 72, 110))
        self._pause_pill_surf.blit(ptxt, ptxt.get_rect(center=(46, 22)))
        print(f"[SURF] driver={pygame.display.get_driver()} full={self._full_w}x{self._full_h} view={self._view_w}x{WINDOW_HEIGHT} mode={self.settings['display_mode']} safe={self._safe_insets}")
        self._perf_timer = 0
        self._perf_frames = 0
        self._perf_bg = 0.0
        self._perf_spr = 0.0
        self._perf_ui = 0.0
        self._perf_draw = 0.0
        self._perf_flip = 0.0

        self.all_sprites = pygame.sprite.Group()
        self._init_battle_entities()

        self.lifecycle = LifecycleManager(
            has_audio=True,
            on_volume_scale=self._apply_audio_duck,
            on_pause=self._on_pause,
            on_resume=self._paint_outer_wings,
        )
        self._apply_audio_setting()
        self.audio['music'].play(-1)

    def _configure_display_surface(self):
        mode = self.settings.get('display_mode', 'immersive')
        if mode == 'immersive':
            self._view_ox = 0
            self._view_w = self._full_w
            self.display_surface = self._window_surf
            self._safe_insets = get_safe_insets(self._view_w, WINDOW_HEIGHT, self._full_w, self._full_h)
        else:
            self._view_ox = (self._full_w - WINDOW_WIDTH) // 2
            self._view_w = WINDOW_WIDTH
            self.display_surface = self._window_surf.subsurface((self._view_ox, 0, WINDOW_WIDTH, WINDOW_HEIGHT))
            sl, st, sr, sb = get_safe_insets(self._full_w, WINDOW_HEIGHT, self._full_w, self._full_h)
            self._safe_insets = (max(0, sl - self._view_ox), st, max(0, sr - self._view_ox), sb)
        _inner_ref = self.display_surface
        pygame.display.get_surface = lambda: _inner_ref

    def _rebuild_bg_and_washes(self):
        dw = self._view_w
        # Smooth cover-scale bg.png edge-to-edge so sky & meadow fill 100% cleanly!
        ow, oh = self._raw_bg_orig.get_size()
        scale = max(dw / float(ow), WINDOW_HEIGHT / float(oh))
        sw, sh = max(dw, int(round(ow * scale))), max(WINDOW_HEIGHT, int(round(oh * scale)))
        big = pygame.transform.scale(self._raw_bg_orig, (sw, sh)).convert()
        bg = pygame.Surface((dw, WINDOW_HEIGHT)).convert()
        bg.blit(big, ((dw - sw) // 2, (WINDOW_HEIGHT - sh) // 2))
        self.bg_surfs['bg'] = bg

        def _baked_wash(rgba):
            s = bg.copy().convert()
            ov = pygame.Surface((dw, WINDOW_HEIGHT), pygame.SRCALPHA, 32).convert_alpha()
            ov.fill(rgba)
            s.blit(ov, (0, 0))
            return s

        # Light airy sunlit sky washes matching bg.png V=0.96! (NO dark navy!)
        self._menu_bg_dim = _baked_wash((232, 248, 252, 128))
        self._settings_bg_dim = _baked_wash((226, 245, 252, 178))
        self._wash_paused = pygame.Surface((dw, WINDOW_HEIGHT), pygame.SRCALPHA, 32).convert_alpha()
        self._wash_paused.fill((224, 244, 252, 172))
        self._wash_gameover = pygame.Surface((dw, WINDOW_HEIGHT), pygame.SRCALPHA, 32).convert_alpha()
        self._wash_gameover.fill((226, 244, 252, 175))

    def _apply_display_mode(self):
        self._configure_display_surface()
        self._rebuild_bg_and_washes()
        self._pause_pill_rect = pygame.Rect(24 + self._safe_insets[0], 22 + self._safe_insets[1], 92, 44)
        # Re-center creatures proportionally on the active canvas!
        ox = (self._view_w - WINDOW_WIDTH) * 0.5
        if hasattr(self, 'player_monsters'):
            for m in self.player_monsters:
                m.rect.midbottom = (int(WINDOW_WIDTH * 0.25 + ox), int(WINDOW_HEIGHT * 0.85))
        if hasattr(self, 'opponent') and self.opponent is not None:
            self.opponent.rect.midbottom = (int(WINDOW_WIDTH * 0.75 + ox), int(WINDOW_HEIGHT * 0.45))
        if hasattr(self, 'ui'):
            self.ui.recompute_layout(self.display_surface, self._safe_insets)
        if hasattr(self, 'opponent_ui'):
            self.opponent_ui.display_surface = self.display_surface
        self._paint_outer_wings()

    def _load_settings(self):
        defaults = {'sound': True, 'rounds': 3, 'display_mode': 'immersive'}
        try:
            if os.path.exists(self.settings_path):
                with open(self.settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'sound' in data: defaults['sound'] = bool(data['sound'])
                    if data.get('rounds') in (3, 5, 7): defaults['rounds'] = data['rounds']
                    if data.get('display_mode') in ('fit', 'immersive'): defaults['display_mode'] = data['display_mode']
        except Exception:
            pass
        return defaults

    def _save_settings(self):
        try:
            with open(self.settings_path, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f)
        except Exception:
            pass

    def _on_pause(self):
        self._save_settings()
        if self.state == 'battle':
            self.state = 'paused'

    def _apply_audio_setting(self):
        if not hasattr(self, 'audio'):
            return
        base = 1.0 if self.settings.get('sound', True) else 0.0
        duck = self.lifecycle.volume_scale if hasattr(self, 'lifecycle') else 1.0
        vol = max(0.0, min(1.0, base * duck))
        for snd in self.audio.values():
            try:
                snd.set_volume(vol)
            except Exception:
                pass

    def _paint_outer_wings(self):
        # Soft sunlit pastel sky-to-meadow gradient matching bg.png (NO dark navy, NO gold divider!)
        if self._view_ox <= 0:
            return
        for y in range(self._full_h):
            t = y / float(max(1, self._full_h - 1))
            r = int(179 + (122 - 179) * t)
            g = int(238 + (206 - 238) * t)
            b = int(234 + (116 - 234) * t)
            pygame.draw.line(self._window_surf, (r, g, b), (0, y), (self._full_w, y))
        pygame.draw.line(self._window_surf, (132, 196, 212), (self._view_ox - 1, 0), (self._view_ox - 1, self._full_h), 2)
        pygame.draw.line(self._window_surf, (132, 196, 212), (self._view_ox + self._view_w, 0), (self._view_ox + self._view_w, self._full_h), 2)

    def _apply_audio_duck(self, _scale):
        self._apply_audio_setting()

    def _init_battle_entities(self):
        self.all_sprites.empty()
        ox = (self._view_w - WINDOW_WIDTH) * 0.5
        player_monster_list = ['Sparchu', 'Jacana', 'Plumette', 'Atrox']
        self.player_monsters = [Monster(name, self.back_surfs[name]) for name in player_monster_list]
        for m in self.player_monsters:
            m.rect.midbottom = (int(WINDOW_WIDTH * 0.25 + ox), int(WINDOW_HEIGHT * 0.85))
        self.monster = self.player_monsters[0]
        self.all_sprites.add(self.monster)
        opponent_name = choice(list(MONSTER_DATA.keys()))
        self.opponent = Opponent(opponent_name, self.front_surfs[opponent_name], self.all_sprites)
        self.opponent.rect.midbottom = (int(WINDOW_WIDTH * 0.75 + ox), int(WINDOW_HEIGHT * 0.45))
        self.ui = UI(self.monster, self.player_monsters, self.simple_surfs, self.get_input, on_click=self._play_click, safe_insets=self._safe_insets)
        self.opponent_ui = OpponentUI(self.opponent)
        self.timers = {
            'player end': Timer(1000, func=self.opponent_turn),
            'opponent end': Timer(1000, func=self.player_turn),
        }

    def reset_game(self):
        self.player_active = True
        self.win_condition = self.settings['rounds']
        self.state = 'battle'
        self.opponent_kills = 0
        self._init_battle_entities()

    def get_input(self, state, data=None):
        if state == 'attack':
            self.apply_attack(self.opponent, data)
        elif state == 'heal':
            self.monster.health += 50
            AttackAnimationSprite(self.monster, self.attack_frames['green'], self.all_sprites)
            self.audio['green'].play()
        elif state == 'switch':
            self.monster.kill()
            self.monster = data
            self.all_sprites.add(self.monster)
            self.ui.monster = self.monster
        elif state == 'escape':
            self.state = 'menu'
            return
        self.player_active = False
        self.timers['player end'].activate()

    def apply_attack(self, target, attack):
        attack_data = ABILITIES_DATA[attack]
        attack_multiplier = ELEMENT_DATA[attack_data['element']][target.element]
        target.health -= attack_data['damage'] * attack_multiplier
        AttackAnimationSprite(target, self.attack_frames[attack_data['animation']], self.all_sprites)
        self.audio[attack_data['animation']].play()

    def opponent_turn(self):
        if self.opponent.health <= 0:
            self.opponent_kills += 1
            if self.opponent_kills >= self.win_condition:
                self.state = 'victory'
                if self.settings.get('sound', True) and 'success' in self.audio:
                    try:
                        self.audio['success'].play()
                    except Exception:
                        pass
            else:
                self.player_active = True
                self.opponent.kill()
                monster_name = choice(list(MONSTER_DATA.keys()))
                self.opponent = Opponent(monster_name, self.front_surfs[monster_name], self.all_sprites)
                self.opponent.rect.midbottom = (int(WINDOW_WIDTH * 0.75 + (self._view_w - WINDOW_WIDTH) * 0.5), int(WINDOW_HEIGHT * 0.45))
                self.opponent_ui.monster = self.opponent
        else:
            attack = choice(self.opponent.abilities)
            self.apply_attack(self.monster, attack)
            self.timers['opponent end'].activate()

    def player_turn(self):
        self.player_active = True
        if self.monster.health <= 0:
            available_monsters = [m for m in self.player_monsters if m.health > 0]
            if available_monsters:
                self.monster.kill()
                self.monster = available_monsters[0]
                self.all_sprites.add(self.monster)
                self.ui.monster = self.monster
            else:
                self.state = 'game_over'

    def update_timers(self):
        for timer in self.timers.values():
            timer.update()

    def import_assets(self):
        self.back_surfs = folder_importer('images', 'back')
        self.front_surfs = folder_importer('images', 'front')
        self.bg_surfs = folder_importer('images', 'other')
        self.simple_surfs = folder_importer('images', 'simple')
        self.attack_frames = tile_importer(4, 'images', 'attacks')
        self.audio = audio_importer('audio')

    def draw_monster_floor(self):
        for sprite in self.all_sprites:
            if isinstance(sprite, Creature):
                floor_rect = self.bg_surfs['floor'].get_rect(center=sprite.rect.midbottom + pygame.Vector2(0, -10))
                self.display_surface.blit(self.bg_surfs['floor'], floor_rect)

    def _play_click(self):
        if self.settings.get('sound', True) and 'click' in self.audio:
            try:
                self.audio['click'].play()
            except Exception:
                pass

    def _draw_arena_btn(self, label, rect, bg=(252, 254, 255), border=(74, 148, 198), text_color=(34, 66, 98)):
        pressed = bool(self._pressed_pos and rect.collidepoint(self._pressed_pos))
        key = (label, rect.width, rect.height, bg, border, text_color, pressed)
        surf = self._menu_btn_cache.get(key)
        if surf is None:
            ck = (254, 0, 253)
            surf = pygame.Surface((rect.width, rect.height + 5)).convert()
            surf.fill(ck)
            surf.set_colorkey(ck, pygame.RLEACCEL)
            lip = tuple(max(0, c - 42) for c in bg)
            if not pressed:
                pygame.draw.rect(surf, lip, (0, 5, rect.width, rect.height), 0, 14)
                pygame.draw.rect(surf, bg, (0, 0, rect.width, rect.height), 0, 14)
                sheen = pygame.Rect(8, 5, max(1, rect.width - 16), max(4, rect.height // 3))
                hi = tuple(min(255, c + 24) for c in bg)
                pygame.draw.rect(surf, hi, sheen, 0, 10)
                pygame.draw.rect(surf, border, (0, 0, rect.width, rect.height), 3, 14)
                ty = rect.height // 2
            else:
                hi_bg = tuple(min(255, c + 16) for c in bg)
                pygame.draw.rect(surf, hi_bg, (0, 5, rect.width, rect.height), 0, 14)
                pygame.draw.rect(surf, border, (0, 5, rect.width, rect.height), 3, 14)
                ty = 5 + rect.height // 2
            txt = self._menu_fonts['btn'].render(label, True, text_color)
            surf.blit(txt, txt.get_rect(center=(rect.width // 2, ty)))
            self._menu_btn_cache[key] = surf
        self.display_surface.blit(surf, rect.topleft)
        self._menu_buttons[label] = rect

    def _draw_menu(self):
        self.display_surface.blit(self._menu_bg_dim, (0, 0))
        self.draw_monster_floor()
        self.all_sprites.draw(self.display_surface)

        dw = self._view_w
        sl, st, sr, sb = self._safe_insets
        cx = sl + (dw - sl - sr) // 2
        tr = self._title_surf.get_rect(center=(cx, 96))
        for ox, oy in ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, -3), (-3, 3), (3, 3)):
            self.display_surface.blit(self._title_white, tr.move(ox, oy))
        self.display_surface.blit(self._title_surf, tr)

        rounds = self.settings['rounds']
        sub = self._sub_cache.get(rounds)
        if sub is None:
            sub = self._menu_fonts['sub'].render(f"WIN {rounds} ROUNDS TO BECOME CHAMPION", True, (36, 78, 114))
            self._sub_cache[rounds] = sub
        sub_rect = sub.get_rect(center=(cx, 152))
        pill = sub_rect.inflate(28, 14)
        pygame.draw.rect(self.display_surface, (246, 252, 255), pill, 0, 14)
        pygame.draw.rect(self.display_surface, (112, 174, 212), pill, 2, 14)
        self.display_surface.blit(sub, sub_rect)

        self._menu_buttons.clear()
        bw, bh = 310, 72
        self._draw_arena_btn("PLAY", pygame.Rect(cx - bw // 2, 268, bw, bh), bg=(74, 186, 110), border=(255, 255, 255), text_color=(255, 255, 255))
        self._draw_arena_btn("SETTINGS", pygame.Rect(cx - bw // 2, 366, bw, bh), bg=(74, 158, 222), border=(255, 255, 255), text_color=(255, 255, 255))
        self._draw_arena_btn("QUIT", pygame.Rect(cx - bw // 2, 464, bw, bh), bg=(232, 98, 88), border=(255, 255, 255), text_color=(255, 255, 255))

        if 'itch' in self._social_icons:
            _ir = self._social_icons['itch'].get_rect(bottomleft=(34 + sl, WINDOW_HEIGHT - 28 - sb))
            self.display_surface.blit(self._social_icons['itch'], _ir)
            self._menu_buttons['__ITCH__'] = _ir.inflate(14, 14)
        if 'github' in self._social_icons:
            _gr = self._social_icons['github'].get_rect(bottomright=(dw - 34 - sr, WINDOW_HEIGHT - 28 - sb))
            self.display_surface.blit(self._social_icons['github'], _gr)
            self._menu_buttons['__GITHUB__'] = _gr.inflate(14, 14)

    def _draw_settings(self):
        self.display_surface.blit(self._settings_bg_dim, (0, 0))

        dw = self._view_w
        sl, _st, sr, _sb = self._safe_insets
        cx = sl + (dw - sl - sr) // 2
        card = pygame.Rect(cx - 300, 74, 600, 572)
        pygame.draw.rect(self.display_surface, (168, 206, 222), card.move(0, 6), 0, 22)
        pygame.draw.rect(self.display_surface, (252, 254, 255), card, 0, 22)
        pygame.draw.rect(self.display_surface, (74, 148, 198), card, 4, 22)

        self.display_surface.blit(self._settings_title_surf, self._settings_title_surf.get_rect(center=(cx, 148)))

        self._menu_buttons.clear()
        bw, bh = 460, 70
        s_lbl = f"SOUND: {'ON' if self.settings['sound'] else 'OFF'}"
        r_lbl = f"ROUNDS TO WIN: {self.settings['rounds']}"
        d_lbl = f"DISPLAY: {self.settings['display_mode'].upper()}"
        self._draw_arena_btn(s_lbl, pygame.Rect(cx - bw // 2, 220, bw, bh), bg=(228, 244, 255), border=(84, 156, 206), text_color=(32, 66, 98))
        self._draw_arena_btn(r_lbl, pygame.Rect(cx - bw // 2, 312, bw, bh), bg=(228, 244, 255), border=(84, 156, 206), text_color=(32, 66, 98))
        self._draw_arena_btn(d_lbl, pygame.Rect(cx - bw // 2, 404, bw, bh), bg=(226, 248, 234), border=(74, 176, 108), text_color=(34, 82, 56))
        self._draw_arena_btn("BACK", pygame.Rect(cx - 150, 520, 300, 68), bg=(74, 186, 110), border=(48, 138, 78), text_color=(255, 255, 255))

    def _draw_paused(self):
        self.display_surface.blit(self.bg_surfs['bg'], (0, 0))
        self.draw_monster_floor()
        self.all_sprites.draw(self.display_surface)
        self.ui.draw()
        self.opponent_ui.draw()
        self.display_surface.blit(self._wash_paused, (0, 0))

        dw = self._view_w
        sl, _st, sr, _sb = self._safe_insets
        cx = sl + (dw - sl - sr) // 2
        card = pygame.Rect(cx - 210, 96, 420, 504)
        pygame.draw.rect(self.display_surface, (168, 206, 222), card.move(0, 6), 0, 22)
        pygame.draw.rect(self.display_surface, (252, 254, 255), card, 0, 22)
        pygame.draw.rect(self.display_surface, (74, 148, 198), card, 4, 22)
        self.display_surface.blit(self._paused_title_surf, self._paused_title_surf.get_rect(center=(cx, 162)))

        self._menu_buttons.clear()
        bw, bh = 310, 64
        self._draw_arena_btn("RESUME", pygame.Rect(cx - bw // 2, 228, bw, bh), bg=(74, 186, 110), border=(48, 138, 78), text_color=(255, 255, 255))
        self._draw_arena_btn("SETTINGS", pygame.Rect(cx - bw // 2, 312, bw, bh), bg=(74, 158, 222), border=(48, 112, 168), text_color=(255, 255, 255))
        self._draw_arena_btn("MAIN MENU", pygame.Rect(cx - bw // 2, 396, bw, bh), bg=(228, 244, 255), border=(84, 156, 206), text_color=(32, 66, 98))
        self._draw_arena_btn("QUIT", pygame.Rect(cx - bw // 2, 480, bw, bh), bg=(232, 98, 88), border=(176, 62, 54), text_color=(255, 255, 255))

    def _draw_battle_pause_pill(self):
        self.display_surface.blit(self._pause_pill_surf, self._pause_pill_rect)
        self._menu_buttons['PAUSE_PILL'] = self._pause_pill_rect

    def _handle_menu_tap(self, pos):
        for label, rect in list(self._menu_buttons.items()):
            if rect.collidepoint(pos):
                self._play_click()
                if self.state == 'menu':
                    if label == 'PLAY':
                        self.reset_game()
                    elif label == 'SETTINGS':
                        self._settings_return = 'menu'
                        self.state = 'settings'
                    elif label == 'QUIT':
                        self.running = False
                    elif label == '__ITCH__':
                        open_url('https://shivamkr12.itch.io/')
                    elif label == '__GITHUB__':
                        open_url('https://github.com/ShivamKR12/Pokemon-Battle-Android')
                elif self.state == 'settings':
                    if label.startswith('SOUND:'):
                        self.settings['sound'] = not self.settings['sound']
                        self._apply_audio_setting()
                        self._save_settings()
                    elif label.startswith('ROUNDS'):
                        cycle = {3: 5, 5: 7, 7: 3}
                        self.settings['rounds'] = cycle.get(self.settings['rounds'], 3)
                        self.win_condition = self.settings['rounds']
                        self._save_settings()
                    elif label.startswith('DISPLAY:'):
                        nxt = 'fit' if self.settings['display_mode'] == 'immersive' else 'immersive'
                        self.settings['display_mode'] = nxt
                        self._apply_display_mode()
                        self._save_settings()
                    elif label == 'BACK':
                        self.state = self._settings_return
                elif self.state == 'paused':
                    if label == 'RESUME':
                        self.state = 'battle'
                    elif label == 'SETTINGS':
                        self._settings_return = 'paused'
                        self.state = 'settings'
                    elif label == 'MAIN MENU':
                        self.state = 'menu'
                    elif label == 'QUIT':
                        self.running = False
                    elif label == '__ITCH__':
                        open_url('https://shivamkr12.itch.io/')
                    elif label == '__GITHUB__':
                        open_url('https://github.com/ShivamKR12/Pokemon-Battle-Android')
                elif self.state in ('victory', 'game_over'):
                    if label == 'PLAY AGAIN':
                        self.reset_game()
                    elif label == 'MAIN MENU':
                        self.state = 'menu'
                    elif label == 'QUIT':
                        self.running = False
                    elif label == '__ITCH__':
                        open_url('https://shivamkr12.itch.io/')
                    elif label == '__GITHUB__':
                        open_url('https://github.com/ShivamKR12/Pokemon-Battle-Android')
                return True
        return False

    def run(self):
        while self.running:
            res = self.lifecycle.wait_if_paused(self.display_surface, self.clock)
            if res == 'quit':
                self.running = False
                break
            dt = min(0.05, self.clock.tick(60) / 1000)

            touch_pos = None
            for event in pygame.event.get():
                if self.lifecycle.handle_event(event):
                    continue
                if event.type == pygame.QUIT:
                    self.running = False
                elif is_back_event(event):
                    if self.state == 'battle':
                        self.state = 'paused'
                    elif self.state == 'paused':
                        self.state = 'battle'
                    elif self.state == 'settings':
                        self.state = self._settings_return
                    elif self.state in ('victory', 'game_over'):
                        self.state = 'menu'
                    else:
                        self.running = False
                elif event.type == pygame.FINGERDOWN:
                    if is_edge_touch(event, bottom_margin=0.05, top_margin=0.02):
                        continue
                    touch_pos = (event.x * self._full_w - self._view_ox, event.y * self._full_h)
                    self._pressed_pos = touch_pos
                elif event.type == pygame.FINGERUP:
                    self._pressed_pos = None
                elif event.type == pygame.MOUSEBUTTONDOWN and not getattr(event, 'touch', False):
                    self._pressed_pos = (event.pos[0] - self._view_ox, event.pos[1])
                elif event.type == pygame.MOUSEBUTTONUP and not getattr(event, 'touch', False):
                    self._pressed_pos = None
                    touch_pos = (event.pos[0] - self._view_ox, event.pos[1])

            _t0 = pygame.time.get_ticks()
            if self.state == 'menu':
                self._draw_menu()
                if touch_pos: self._handle_menu_tap(touch_pos)
            elif self.state == 'settings':
                self._draw_settings()
                if touch_pos: self._handle_menu_tap(touch_pos)
            elif self.state == 'paused':
                self._draw_paused()
                if touch_pos: self._handle_menu_tap(touch_pos)
            elif self.state == 'battle':
                self.update_timers()
                self.all_sprites.update(dt)
                if touch_pos and self._menu_buttons.get('PAUSE_PILL') and self._menu_buttons['PAUSE_PILL'].inflate(12, 12).collidepoint(touch_pos):
                    self.state = 'paused'
                    touch_pos = None
                elif self.player_active:
                    self.ui.update()
                    if touch_pos:
                        self.ui.handle_touch(touch_pos)

                _tb0 = pygame.time.get_ticks()
                self.display_surface.blit(self.bg_surfs['bg'], (0, 0))
                _tb1 = pygame.time.get_ticks()
                self.draw_monster_floor()
                self.all_sprites.draw(self.display_surface)
                _tb2 = pygame.time.get_ticks()
                self.ui.draw()
                self.opponent_ui.draw()
                self._menu_buttons.clear()
                self._draw_battle_pause_pill()
                _tb3 = pygame.time.get_ticks()
                self._perf_bg += (_tb1 - _tb0)
                self._perf_spr += (_tb2 - _tb1)
                self._perf_ui += (_tb3 - _tb2)
            else:
                self.display_surface.blit(self.bg_surfs['bg'], (0, 0))
                self.draw_monster_floor()
                self.all_sprites.draw(self.display_surface)
                self.ui.draw()
                self.opponent_ui.draw()

                self.display_surface.blit(self._wash_gameover, (0, 0))

                dw = self._view_w
                sl, _st, sr, _sb = self._safe_insets
                cx = sl + (dw - sl - sr) // 2
                t_surf = self._gameover_surfs['victory' if self.state == 'victory' else 'game_over']
                t_rect = t_surf.get_rect(center=(cx, 195))
                t_bg = self._menu_fonts['gameover'].render('VICTORY!' if self.state == 'victory' else 'GAME OVER', True, (255, 255, 255))
                for ox, oy in ((-4, 0), (4, 0), (0, -4), (0, 4)):
                    self.display_surface.blit(t_bg, t_rect.move(ox, oy))
                self.display_surface.blit(t_surf, t_rect)

                self._menu_buttons.clear()
                bw, bh = 310, 68
                self._draw_arena_btn("PLAY AGAIN", pygame.Rect(cx - bw // 2, 310, bw, bh), bg=(74, 186, 110), border=(255, 255, 255), text_color=(255, 255, 255))
                self._draw_arena_btn("MAIN MENU", pygame.Rect(cx - bw // 2, 400, bw, bh), bg=(74, 158, 222), border=(255, 255, 255), text_color=(255, 255, 255))
                self._draw_arena_btn("QUIT", pygame.Rect(cx - bw // 2, 490, bw, bh), bg=(232, 98, 88), border=(255, 255, 255), text_color=(255, 255, 255))
                if touch_pos:
                    self._handle_menu_tap(touch_pos)

            _t1 = pygame.time.get_ticks()
            pygame.display.flip()
            _t2 = pygame.time.get_ticks()
            self._perf_frames += 1
            self._perf_draw += (_t1 - _t0)
            self._perf_flip += (_t2 - _t1)
            if _t2 - self._perf_timer >= 2000:
                n = max(1, self._perf_frames)
                print(f"[PERF] state={self.state} fps={self.clock.get_fps():.1f} draw={self._perf_draw/n:.1f}ms (bg={self._perf_bg/n:.1f} spr={self._perf_spr/n:.1f} ui={self._perf_ui/n:.1f}) flip={self._perf_flip/n:.1f}ms")
                self._perf_timer = _t2
                self._perf_frames = 0
                self._perf_bg = self._perf_spr = self._perf_ui = self._perf_draw = self._perf_flip = 0.0

        self._save_settings()
        self.lifecycle.shutdown()
        pygame.quit()
        sys.exit()


if __name__ == '__main__':
    game = Game()
    game.run()
