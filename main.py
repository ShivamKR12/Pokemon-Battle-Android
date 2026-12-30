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
from android_lifecycle import LifecycleManager, is_back_event, is_edge_touch, open_url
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
        self._view_ox = (self._full_w - WINDOW_WIDTH) // 2
        self._window_surf = pygame.display.set_mode((self._full_w, self._full_h), pygame.SCALED | pygame.FULLSCREEN)
        self.display_surface = self._window_surf.subsurface((self._view_ox, 0, WINDOW_WIDTH, WINDOW_HEIGHT))
        # Redirect get_surface() so UI/OpponentUI stay locked to the centered 1280x720 arena!
        _orig_get_surface = pygame.display.get_surface
        _inner_ref = self.display_surface
        pygame.display.get_surface = lambda: _inner_ref
        self._paint_outer_wings()
        self.clock = pygame.time.Clock()
        self.running = True

        self.settings_path = os.path.join(os.path.expanduser("~"), ".pokemon_battle_settings.json")
        self.settings = self._load_settings()
        self.win_condition = self.settings['rounds']

        self.import_assets()
        self.bg_surfs['bg'] = pygame.transform.scale(self.bg_surfs['bg'], (WINDOW_WIDTH, WINDOW_HEIGHT)).convert()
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
                _s = pygame.transform.scale(_s, (68, 68))
                self._social_icons[_k] = to_fast_colorkey(_s)
            except Exception:
                pass
        self._menu_fonts = {
            'title': pygame.font.Font(None, 86),
            'sub': pygame.font.Font(None, 32),
            'btn': pygame.font.Font(None, 42),
            'small': pygame.font.Font(None, 28),
            'gameover': pygame.font.Font(None, 132),
        }
        # Pre-bake opaque dimmed backdrops (ZERO per-frame 1280x720 alpha blending!)
        def _baked_wash(rgba):
            s = self.bg_surfs['bg'].copy().convert()
            ov = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA, 32).convert_alpha()
            ov.fill(rgba)
            s.blit(ov, (0, 0))
            return s

        self._menu_bg_dim = _baked_wash((20, 40, 74, 130))
        self._settings_bg_dim = _baked_wash((16, 30, 58, 190))
        self._wash_paused = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA, 32).convert_alpha()
        self._wash_paused.fill((12, 22, 44, 180))
        self._wash_gameover = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA, 32).convert_alpha()
        self._wash_gameover.fill((12, 22, 40, 185))
        self._title_shadow = self._menu_fonts['title'].render("POKEMON BATTLE", True, (18, 30, 54))
        self._title_surf = self._menu_fonts['title'].render("POKEMON BATTLE", True, (255, 232, 120))
        self._settings_title_surf = self._menu_fonts['title'].render("SETTINGS", True, (28, 52, 92))
        self._paused_title_surf = self._menu_fonts['title'].render("PAUSED", True, (255, 232, 120))
        self._sub_cache = {}
        self._gameover_surfs = {
            'victory': self._menu_fonts['gameover'].render('VICTORY!', True, (120, 240, 145)),
            'game_over': self._menu_fonts['gameover'].render('GAME OVER', True, (255, 108, 102)),
        }
        self._pause_pill_rect = pygame.Rect(24, 22, 92, 44)
        self._pause_pill_surf = pygame.Surface((92, 44)).convert()
        self._pause_pill_surf.fill((254, 0, 253))
        self._pause_pill_surf.set_colorkey((254, 0, 253), pygame.RLEACCEL)
        pygame.draw.rect(self._pause_pill_surf, (28, 52, 92), (0, 0, 92, 44), 0, 22)
        pygame.draw.rect(self._pause_pill_surf, (255, 232, 120), (0, 0, 92, 44), 3, 22)
        ptxt = self._menu_fonts['small'].render("PAUSE", True, (255, 255, 255))
        self._pause_pill_surf.blit(ptxt, ptxt.get_rect(center=(46, 22)))
        print(f"[SURF] driver={pygame.display.get_driver()} disp_bits={self.display_surface.get_bitsize()} disp_masks={self.display_surface.get_masks()} bg_bits={self.bg_surfs['bg'].get_bitsize()} bg_masks={self.bg_surfs['bg'].get_masks()} floor_bits={self.bg_surfs['floor'].get_bitsize()} floor_masks={self.bg_surfs['floor'].get_masks()}")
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

    def _load_settings(self):
        defaults = {'sound': True, 'rounds': 3}
        try:
            if os.path.exists(self.settings_path):
                with open(self.settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'sound' in data: defaults['sound'] = bool(data['sound'])
                    if data.get('rounds') in (3, 5, 7): defaults['rounds'] = data['rounds']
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
        # Soft sunlit sky-to-meadow vertical gradient matching bg.png (zero black bars!)
        if self._view_ox <= 0:
            return
        for y in range(self._full_h):
            t = y / float(max(1, self._full_h - 1))
            r = int(96 + (72 - 96) * t)
            g = int(152 + (116 - 152) * t)
            b = int(196 + (120 - 196) * t)
            pygame.draw.line(self._window_surf, (r, g, b), (0, y), (self._full_w, y))
        pygame.draw.line(self._window_surf, (255, 232, 120), (self._view_ox - 2, 0), (self._view_ox - 2, self._full_h), 2)
        pygame.draw.line(self._window_surf, (255, 232, 120), (self._view_ox + WINDOW_WIDTH + 1, 0), (self._view_ox + WINDOW_WIDTH + 1, self._full_h), 2)

    def _apply_audio_duck(self, _scale):
        self._apply_audio_setting()

    def _init_battle_entities(self):
        self.all_sprites.empty()
        player_monster_list = ['Sparchu', 'Jacana', 'Plumette', 'Atrox']
        self.player_monsters = [Monster(name, self.back_surfs[name]) for name in player_monster_list]
        self.monster = self.player_monsters[0]
        self.all_sprites.add(self.monster)
        opponent_name = choice(list(MONSTER_DATA.keys()))
        self.opponent = Opponent(opponent_name, self.front_surfs[opponent_name], self.all_sprites)
        self.ui = UI(self.monster, self.player_monsters, self.simple_surfs, self.get_input, on_click=self._play_click)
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

    def _draw_arena_btn(self, label, rect, bg=(255, 255, 255), border=(34, 62, 108), text_color=(28, 44, 72)):
        pressed = bool(self._pressed_pos and rect.collidepoint(self._pressed_pos))
        key = (label, rect.width, rect.height, bg, border, text_color, pressed)
        surf = self._menu_btn_cache.get(key)
        if surf is None:
            ck = (254, 0, 253)
            surf = pygame.Surface((rect.width, rect.height + 5)).convert()
            surf.fill(ck)
            surf.set_colorkey(ck, pygame.RLEACCEL)
            if not pressed:
                pygame.draw.rect(surf, (20, 38, 68), (0, 5, rect.width, rect.height), 0, 14)
                pygame.draw.rect(surf, bg, (0, 0, rect.width, rect.height), 0, 14)
                sheen = pygame.Rect(8, 5, max(1, rect.width - 16), max(4, rect.height // 3))
                hi = tuple(min(255, c + 24) for c in bg)
                pygame.draw.rect(surf, hi, sheen, 0, 10)
                pygame.draw.rect(surf, border, (0, 0, rect.width, rect.height), 4, 14)
                ty = rect.height // 2
            else:
                hi_bg = tuple(min(255, c + 18) for c in bg)
                pygame.draw.rect(surf, hi_bg, (0, 5, rect.width, rect.height), 0, 14)
                pygame.draw.rect(surf, border, (0, 5, rect.width, rect.height), 4, 14)
                ty = 5 + rect.height // 2
            txt = self._menu_fonts['btn'].render(label, True, text_color)
            surf.blit(txt, txt.get_rect(center=(rect.width // 2, ty)))
            self._menu_btn_cache[key] = surf
        self.display_surface.blit(surf, rect.topleft)
        self._menu_buttons[label] = rect

    def _draw_menu(self):
        # Pre-baked dimmed sunlit arena backdrop + showcasing monsters (fast opaque blit!)
        self.display_surface.blit(self._menu_bg_dim, (0, 0))
        self.draw_monster_floor()
        self.all_sprites.draw(self.display_surface)

        cx = WINDOW_WIDTH // 2
        tr = self._title_surf.get_rect(center=(cx, 130))
        self.display_surface.blit(self._title_shadow, tr.move(4, 4))
        self.display_surface.blit(self._title_surf, tr)

        rounds = self.settings['rounds']
        sub = self._sub_cache.get(rounds)
        if sub is None:
            sub = self._menu_fonts['sub'].render(f"WIN {rounds} ROUNDS TO BECOME CHAMPION", True, (240, 248, 255))
            self._sub_cache[rounds] = sub
        self.display_surface.blit(sub, sub.get_rect(center=(cx, 192)))

        self._menu_buttons.clear()
        bw, bh = 310, 72
        self._draw_arena_btn("PLAY", pygame.Rect(cx - bw // 2, 268, bw, bh), bg=(255, 224, 96), border=(28, 46, 82))
        self._draw_arena_btn("SETTINGS", pygame.Rect(cx - bw // 2, 366, bw, bh), bg=(232, 244, 255), border=(34, 72, 122))
        self._draw_arena_btn("QUIT", pygame.Rect(cx - bw // 2, 464, bw, bh), bg=(245, 118, 108), border=(92, 26, 26), text_color=(255, 255, 255))

        if 'itch' in self._social_icons:
            _ir = self._social_icons['itch'].get_rect(bottomleft=(34, WINDOW_HEIGHT - 28))
            self.display_surface.blit(self._social_icons['itch'], _ir)
            self._menu_buttons['__ITCH__'] = _ir.inflate(14, 14)
        if 'github' in self._social_icons:
            _gr = self._social_icons['github'].get_rect(bottomright=(WINDOW_WIDTH - 34, WINDOW_HEIGHT - 28))
            self.display_surface.blit(self._social_icons['github'], _gr)
            self._menu_buttons['__GITHUB__'] = _gr.inflate(14, 14)

    def _draw_settings(self):
        self.display_surface.blit(self._settings_bg_dim, (0, 0))

        cx = WINDOW_WIDTH // 2
        card = pygame.Rect(cx - 290, 96, 580, 528)
        pygame.draw.rect(self.display_surface, (242, 247, 255), card, 0, 20)
        pygame.draw.rect(self.display_surface, (34, 72, 122), card, 5, 20)

        self.display_surface.blit(self._settings_title_surf, self._settings_title_surf.get_rect(center=(cx, 170)))

        self._menu_buttons.clear()
        bw, bh = 440, 72
        s_lbl = f"SOUND: {'ON' if self.settings['sound'] else 'OFF'}"
        r_lbl = f"ROUNDS TO WIN: {self.settings['rounds']}"
        self._draw_arena_btn(s_lbl, pygame.Rect(cx - bw // 2, 258, bw, bh), bg=(214, 234, 255))
        self._draw_arena_btn(r_lbl, pygame.Rect(cx - bw // 2, 356, bw, bh), bg=(214, 234, 255))
        self._draw_arena_btn("BACK", pygame.Rect(cx - 150, 488, 300, 68), bg=(255, 224, 96))

    def _draw_paused(self):
        self.display_surface.blit(self.bg_surfs['bg'], (0, 0))
        self.draw_monster_floor()
        self.all_sprites.draw(self.display_surface)
        self.ui.draw()
        self.opponent_ui.draw()
        self.display_surface.blit(self._wash_paused, (0, 0))

        cx = WINDOW_WIDTH // 2
        self.display_surface.blit(self._paused_title_surf, self._paused_title_surf.get_rect(center=(cx, 150)))

        self._menu_buttons.clear()
        bw, bh = 320, 68
        self._draw_arena_btn("RESUME", pygame.Rect(cx - bw // 2, 230, bw, bh), bg=(255, 224, 96))
        self._draw_arena_btn("SETTINGS", pygame.Rect(cx - bw // 2, 318, bw, bh), bg=(232, 244, 255))
        self._draw_arena_btn("MAIN MENU", pygame.Rect(cx - bw // 2, 406, bw, bh), bg=(214, 228, 244))
        self._draw_arena_btn("QUIT", pygame.Rect(cx - bw // 2, 494, bw, bh), bg=(245, 118, 108), border=(92, 26, 26), text_color=(255, 255, 255))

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

                cx = WINDOW_WIDTH // 2
                t_surf = self._gameover_surfs['victory' if self.state == 'victory' else 'game_over']
                self.display_surface.blit(t_surf, t_surf.get_rect(center=(cx, 195)))

                self._menu_buttons.clear()
                bw, bh = 310, 68
                self._draw_arena_btn("PLAY AGAIN", pygame.Rect(cx - bw // 2, 310, bw, bh), bg=(255, 224, 96))
                self._draw_arena_btn("MAIN MENU", pygame.Rect(cx - bw // 2, 400, bw, bh), bg=(232, 244, 255))
                self._draw_arena_btn("QUIT", pygame.Rect(cx - bw // 2, 490, bw, bh), bg=(245, 118, 108), border=(92, 26, 26), text_color=(255, 255, 255))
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
