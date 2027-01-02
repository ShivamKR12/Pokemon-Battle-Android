from settings import *


def _move_rect(rect, **kwargs):
    for _k, _v in kwargs.items():
        setattr(rect, _k, _v)
    return rect


class UI:
    """
    Responsive, tactile Pokemon Battle action UI:
    - Compact 2x2 glossy stadium button cards with depth lip & pressed sink feedback
    - Never overlaps monsters or attack animations (stays inside quad_rect/switch_rect)
    - Crisp click SFX callback on every action tap
    """

    def __init__(self, monster, player_monsters, simple_surfs, get_input, on_click=None, safe_insets=(0, 0, 0, 0)):
        self.display_surface = pygame.display.get_surface()
        self.font = pygame.font.Font(None, 32)
        self.small_font = pygame.font.Font(None, 24)
        self.safe_insets = tuple(safe_insets) if safe_insets else (0, 0, 0, 0)
        self.monster = monster
        self.simple_surfs = simple_surfs
        self.get_input = get_input
        self.on_click = on_click
        self.recompute_layout(self.display_surface, self.safe_insets)

        # UI Config
        self.general_options = ['attack', 'heal', 'switch', 'escape']
        self.state = 'general'
        self.rows, self.cols = 2, 2
        self.visible_monsters = 4
        self.player_monsters = player_monsters
        self.available_monsters = [m for m in self.player_monsters if m != self.monster and m.health > 0]
        self.switch_index = 0

        self._text_cache = {}
        self._pressed_idx = -1
        self._press_until = 0

        # Fresh sunlit color accents per general action (soft sky-aligned elevation lips, zero dark black!)
        self._option_colors = {
            'attack': ((232, 96, 84), (176, 62, 54), (255, 255, 255)),
            'heal': ((74, 186, 110), (48, 138, 78), (255, 255, 255)),
            'switch': ((74, 158, 222), (48, 112, 168), (255, 255, 255)),
            'escape': ((146, 166, 184), (104, 124, 142), (255, 255, 255)),
        }

    def recompute_layout(self, display_surface, safe_insets=(0, 0, 0, 0)):
        self.display_surface = display_surface
        self.safe_insets = tuple(safe_insets) if safe_insets else (0, 0, 0, 0)
        dw, dh = self.display_surface.get_size()
        sl, _st, sr, sb = self.safe_insets
        # Anchor cleanly near right half inside safe cutout bounds
        cx_shift = max(0, (dw - WINDOW_WIDTH) // 2)
        self.left = min(dw - sr - 462, max(sl + 20, WINDOW_WIDTH / 2 - 100 + cx_shift))
        self.top = dh / 2 + 50 - sb
        self.quad_rect = pygame.Rect(int(self.left + 40), int(self.top + 60), 400, 200)
        self.switch_rect = pygame.Rect(int(self.left + 40), int(self.top - 140), 400, 400)

    def _render_text(self, text, color, font=None):
        f = font or self.font
        key = (text, color, id(f))
        surf = self._text_cache.get(key)
        if surf is None:
            surf = f.render(text, True, color)
            self._text_cache[key] = surf
        return surf

    def _fire_click(self):
        if self.on_click:
            try:
                self.on_click()
            except Exception:
                pass

    def _cell_rect(self, idx):
        pad = 8
        cw = (self.quad_rect.width - pad * (self.cols + 1)) / self.cols
        ch = (self.quad_rect.height - pad * (self.rows + 1)) / self.rows
        col = idx % self.cols
        row = idx // self.cols
        return pygame.Rect(
            int(self.quad_rect.left + pad + col * (cw + pad)),
            int(self.quad_rect.top + pad + row * (ch + pad)),
            int(cw),
            int(ch),
        )

    def handle_touch(self, touch_pos, is_down=True):
        """Processes a scaled tap/click point with tactile press feedback + sound."""
        tx, ty = touch_pos

        if self.state == 'general':
            for i in range(4):
                if self._cell_rect(i).collidepoint(tx, ty):
                    self._pressed_idx = i
                    self._press_until = pygame.time.get_ticks() + 110
                    self._fire_click()
                    chosen_option = self.general_options[i]
                    if chosen_option == 'heal':
                        self.get_input('heal')
                    elif chosen_option == 'escape':
                        self.get_input('escape')
                    else:
                        self.state = chosen_option
                    return

        elif self.state == 'attack':
            for i in range(min(4, len(self.monster.abilities))):
                if self._cell_rect(i).collidepoint(tx, ty):
                    self._pressed_idx = i
                    self._press_until = pygame.time.get_ticks() + 110
                    self._fire_click()
                    attack = self.monster.abilities[i]
                    self.get_input(self.state, attack)
                    self.state = 'general'
                    return
            # Tap outside to cancel back to general
            if not self.quad_rect.collidepoint(tx, ty):
                self._fire_click()
                self.state = 'general'

        elif self.state == 'switch':
            if self.switch_rect.collidepoint(tx, ty):
                row_height = self.switch_rect.height / self.visible_monsters
                v_offset = 0 if self.switch_index < self.visible_monsters else -(self.switch_index - self.visible_monsters + 1) * row_height
                for i in range(len(self.available_monsters)):
                    item_y_center = self.switch_rect.top + (row_height / 2) + (row_height * i) + v_offset
                    item_rect = pygame.Rect(self.switch_rect.left + 8, item_y_center - (row_height / 2) + 4, self.switch_rect.width - 16, row_height - 8)
                    if item_rect.collidepoint(tx, ty):
                        self._pressed_idx = i
                        self._press_until = pygame.time.get_ticks() + 110
                        self._fire_click()
                        self.get_input(self.state, self.available_monsters[i])
                        self.state = 'general'
                        return
            else:
                self._fire_click()
                self.state = 'general'

    def _draw_tactile_tile(self, rect, label, bg_rgb, lip_rgb, text_rgb, pressed=False, sub_label=None):
        elev = 4
        if pressed:
            face = rect.move(0, elev)
            fill = tuple(min(255, c + 24) for c in bg_rgb)
        else:
            pygame.draw.rect(self.display_surface, lip_rgb, rect.move(0, elev), 0, 10)
            face = rect
            fill = bg_rgb
        pygame.draw.rect(self.display_surface, fill, face, 0, 10)
        sheen = pygame.Rect(face.left + 6, face.top + 4, max(1, face.width - 12), max(3, face.height // 3))
        pygame.draw.rect(self.display_surface, tuple(min(255, c + 22) for c in fill), sheen, 0, 7)
        pygame.draw.rect(self.display_surface, (255, 255, 255) if pressed else lip_rgb, face, 2, 10)

        cy = face.centery - (7 if sub_label else 0)
        txt = self._render_text(label.upper(), text_rgb)
        self.display_surface.blit(txt, txt.get_rect(center=(face.centerx, cy)))
        if sub_label:
            stxt = self._render_text(sub_label, text_rgb, self.small_font)
            self.display_surface.blit(stxt, stxt.get_rect(center=(face.centerx, face.centery + 13)))

    def quad_select(self, options):
        # Soft sunlit frosted white container matching bg.png sky/meadow!
        pygame.draw.rect(self.display_surface, (168, 206, 222), self.quad_rect.move(0, 4), 0, 12)
        pygame.draw.rect(self.display_surface, (250, 254, 255), self.quad_rect, 0, 12)
        pygame.draw.rect(self.display_surface, (74, 148, 198), self.quad_rect, 3, 12)

        now = pygame.time.get_ticks()
        active_p = self._pressed_idx if now < self._press_until else -1

        for i in range(min(4, len(options))):
            opt = options[i]
            rect = self._cell_rect(i)
            if self.state == 'general':
                bg, lip, tc = self._option_colors.get(opt, ((74, 158, 222), (48, 112, 168), (255, 255, 255)))
                self._draw_tactile_tile(rect, opt, bg, lip, tc, pressed=(i == active_p))
            else:
                adata = ABILITIES_DATA.get(opt, {})
                elem = adata.get('element', 'normal')
                dmg = adata.get('damage', '')
                elem_col = {
                    'fire': ((238, 122, 66), (182, 82, 36)),
                    'water': ((72, 168, 232), (46, 118, 174)),
                    'plant': ((78, 184, 114), (48, 134, 78)),
                }.get(elem, ((124, 148, 176), (86, 108, 134)))
                sub = f"{elem.capitalize()} • {dmg}" if dmg else elem.capitalize()
                self._draw_tactile_tile(rect, opt, elem_col[0], elem_col[1], (255, 255, 255), pressed=(i == active_p), sub_label=sub)

    def switch(self):
        pygame.draw.rect(self.display_surface, (168, 206, 222), self.switch_rect.move(0, 4), 0, 12)
        pygame.draw.rect(self.display_surface, (250, 254, 255), self.switch_rect, 0, 12)
        pygame.draw.rect(self.display_surface, (74, 148, 198), self.switch_rect, 3, 12)

        now = pygame.time.get_ticks()
        active_p = self._pressed_idx if now < self._press_until else -1

        row_h = self.switch_rect.height / self.visible_monsters
        v_offset = 0 if self.switch_index < self.visible_monsters else -(self.switch_index - self.visible_monsters + 1) * row_h
        for i in range(len(self.available_monsters)):
            m = self.available_monsters[i]
            item_rect = pygame.Rect(
                int(self.switch_rect.left + 8),
                int(self.switch_rect.top + row_h * i + v_offset + 5),
                int(self.switch_rect.width - 16),
                int(row_h - 10),
            )
            if not self.switch_rect.collidepoint(item_rect.center):
                continue
            bg = (232, 245, 255) if i != active_p else (196, 232, 255)
            lip = (96, 152, 196)
            face = item_rect.move(0, 3 if i == active_p else 0)
            if i != active_p:
                pygame.draw.rect(self.display_surface, lip, item_rect.move(0, 3), 0, 10)
            pygame.draw.rect(self.display_surface, bg, face, 0, 10)
            pygame.draw.rect(self.display_surface, lip, face, 2, 10)

            simple_surf = self.simple_surfs[m.name]
            self.display_surface.blit(simple_surf, simple_surf.get_rect(center=(face.left + 54, face.centery)))
            name_surf = self._render_text(m.name, (34, 62, 92))
            self.display_surface.blit(name_surf, name_surf.get_rect(midleft=(face.left + 104, face.centery - 10)))
            hp_rect = pygame.Rect(face.left + 104, face.centery + 8, face.width - 124, 12)
            pygame.draw.rect(self.display_surface, (206, 224, 236), hp_rect, 0, 5)
            self.draw_bar(hp_rect, m.health, m.max_health)

    def stats(self):
        rect = pygame.Rect(int(self.left), int(self.top), 250, 80)
        pygame.draw.rect(self.display_surface, (168, 206, 222), rect.move(0, 4), 0, 10)
        pygame.draw.rect(self.display_surface, (252, 254, 255), rect, 0, 10)
        pygame.draw.rect(self.display_surface, (74, 148, 198), rect, 3, 10)

        name_surf = self._render_text(self.monster.name, (34, 62, 92))
        name_rect = name_surf.get_rect(topleft=rect.topleft + pygame.Vector2(rect.width * 0.05, 12))
        self.display_surface.blit(name_surf, name_rect)

        health_rect = pygame.Rect(name_rect.left, name_rect.bottom + 10, rect.width * 0.9, 18)
        pygame.draw.rect(self.display_surface, (214, 228, 238), health_rect, 0, 6)
        self.draw_bar(health_rect, self.monster.health, self.monster.max_health)

    def draw_bar(self, rect, value, max_value):
        ratio = rect.width / max(1, max_value)
        pct = max(0.0, min(1.0, value / max(1, max_value)))
        col = (74, 196, 106) if pct > 0.5 else ((238, 168, 68) if pct > 0.25 else (232, 92, 82))
        progress_rect = pygame.Rect(rect.topleft, (max(0, int(value * ratio)), rect.height))
        pygame.draw.rect(self.display_surface, col, progress_rect, 0, 6)

    def update(self):
        self.available_monsters = [m for m in self.player_monsters if m != self.monster and m.health > 0]

    def draw(self):
        match self.state:
            case 'general': self.quad_select(self.general_options)
            case 'attack': self.quad_select(self.monster.abilities)
            case 'switch': self.switch()

        if self.state != 'switch':
            self.stats()


class OpponentUI:
    def __init__(self, monster):
        self.display_surface = pygame.display.get_surface()
        self.monster = monster
        self.font = pygame.font.Font(None, 30)
        self._text_cache = {}

    def _render_text(self, text, color):
        key = (text, color)
        surf = self._text_cache.get(key)
        if surf is None:
            surf = self.font.render(text, True, color)
            self._text_cache[key] = surf
        return surf

    def draw(self):
        rect = _move_rect(pygame.Rect((0, 0), (250, 80)), bottomright=(self.monster.rect.left - 20, self.monster.rect.centery))
        if rect.left < 16:
            rect = _move_rect(pygame.Rect((0, 0), (250, 80)), midbottom=(self.monster.rect.centerx, self.monster.rect.top - 20))

        pygame.draw.rect(self.display_surface, (168, 206, 222), rect.move(0, 4), 0, 10)
        pygame.draw.rect(self.display_surface, (252, 254, 255), rect, 0, 10)
        pygame.draw.rect(self.display_surface, (74, 148, 198), rect, 3, 10)

        name_surf = self._render_text(self.monster.name, (34, 62, 92))
        name_rect = name_surf.get_rect(topleft=rect.topleft + pygame.Vector2(rect.width * 0.05, 12))
        self.display_surface.blit(name_surf, name_rect)

        health_rect = pygame.Rect(name_rect.left, name_rect.bottom + 10, rect.width * 0.9, 18)
        ratio = health_rect.width / max(1, self.monster.max_health)
        pct = max(0.0, min(1.0, self.monster.health / max(1, self.monster.max_health)))
        col = (74, 196, 106) if pct > 0.5 else ((238, 168, 68) if pct > 0.25 else (232, 92, 82))
        progress_rect = pygame.Rect(health_rect.topleft, (max(0, int(self.monster.health * ratio)), health_rect.height))
        pygame.draw.rect(self.display_surface, (214, 228, 238), health_rect, 0, 6)
        pygame.draw.rect(self.display_surface, col, progress_rect, 0, 6)
