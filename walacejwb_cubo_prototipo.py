import ctypes
import itertools
import json
import math
import sys
import numpy as np
import pygame

PROJECT_NAME = "walacejwb cubo protótipo"
WIDTH, HEIGHT = 1040, 820
FPS = 60
TWO_PI = 2.0 * math.pi
PHI = (1.0 + math.sqrt(5.0)) * 0.5  # Razão áurea: órbitas infinitas que nunca se repetem

# Cor chave interna para transparência de janela no Windows (nunca usada pelo cubo preto)
WIN_COLORKEY = (255, 0, 255)

# Constantes físicas de referência (átomo de Carbono-12)
ATOM_DIAMETER_ANGSTROM = 1.40
ATOM_DIAMETER_PM = 140.0
ATOM_DIAMETER_M = 1.40e-10

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

class WindowsTransparencyBridge:
    """Ativa fundo transparente nativo no Windows e rastreia o cursor sobre áreas transparentes."""

    def __init__(self):
        self.active = False
        self.hwnd = None
        self._user32 = None
        if sys.platform != "win32":
            return

        try:
            wm_info = pygame.display.get_wm_info()
            hwnd = wm_info.get("window")
            if not hwnd:
                return

            user32 = ctypes.windll.user32
            is_64 = ctypes.sizeof(ctypes.c_void_p) == 8
            get_long = user32.GetWindowLongPtrW if is_64 else user32.GetWindowLongW
            set_long = user32.SetWindowLongPtrW if is_64 else user32.SetWindowLongW

            ptr_t = ctypes.c_ssize_t if is_64 else ctypes.c_long
            get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
            get_long.restype = ptr_t
            set_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ptr_t]
            set_long.restype = ptr_t

            user32.SetLayeredWindowAttributes.argtypes = [
                ctypes.c_void_p,
                ctypes.c_uint32,
                ctypes.c_ubyte,
                ctypes.c_uint32,
            ]
            user32.SetLayeredWindowAttributes.restype = ctypes.c_int
            user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
            user32.ScreenToClient.argtypes = [ctypes.c_void_p, ctypes.POINTER(POINT)]

            gwl_exstyle = -20
            ws_ex_layered = 0x00080000
            lwa_colorkey = 0x00000001

            style = get_long(hwnd, gwl_exstyle)
            set_long(hwnd, gwl_exstyle, style | ws_ex_layered)

            r, g, b = WIN_COLORKEY
            colorref = r | (g << 8) | (b << 16)
            ok = user32.SetLayeredWindowAttributes(hwnd, colorref, 0, lwa_colorkey)
            if ok:
                self.active = True
                self.hwnd = hwnd
                self._user32 = user32
        except Exception:
            self.active = False

    def get_client_cursor(self):
        """Retorna (x, y) do mouse na janela mesmo quando passa sobre o fundo transparente."""
        if not self.active or not self._user32 or not self.hwnd:
            return None
        pt = POINT()
        if self._user32.GetCursorPos(ctypes.byref(pt)):
            self._user32.ScreenToClient(self.hwnd, ctypes.byref(pt))
            return float(pt.x), float(pt.y)
        return None

def create_tesseract_geometry():
    """Gera a geometria exata em float64 do hipercubo 4D [-1, 1]^4 (aresta a = 2.0)."""
    vertices = np.array(list(itertools.product([-1.0, 1.0], repeat=4)), dtype=np.float64)
    v_to_idx = {tuple(v): idx for idx, v in enumerate(vertices)}

    edges = []
    neighbors = {i: [] for i in range(len(vertices))}
    for i in range(len(vertices)):
        for j in range(i + 1, len(vertices)):
            if np.sum(np.abs(vertices[i] - vertices[j])) == 2.0:
                edges.append((i, j))
                neighbors[i].append(j)
                neighbors[j].append(i)

    neighbor_table = np.array([neighbors[i] for i in range(len(vertices))], dtype=np.int32)

    faces = []
    face_centers = []
    face_u_axes = []
    face_v_axes = []
    for f1, f2 in itertools.combinations(range(4), 2):
        fixed = [a for a in range(4) if a not in (f1, f2)]
        for s1, s2 in itertools.product([-1.0, 1.0], repeat=2):
            corners = []
            for u, v in [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]:
                coord = [0.0, 0.0, 0.0, 0.0]
                coord[fixed[0]] = s1
                coord[fixed[1]] = s2
                coord[f1] = u
                coord[f2] = v
                corners.append(v_to_idx[tuple(coord)])
            faces.append(tuple(corners))
            p0, p1, p2, p3 = [vertices[c] for c in corners]
            face_centers.append(0.25 * (p0 + p1 + p2 + p3))
            face_u_axes.append(0.5 * (p1 - p0))
            face_v_axes.append(0.5 * (p3 - p0))

    cells = []
    for axis in range(4):
        for sign in (-1.0, 1.0):
            cell_verts = [idx for idx, v in enumerate(vertices) if v[axis] == sign]
            cells.append({"eixo": "XYZW"[axis], "lado": int(sign), "vertices": cell_verts})

    return (
        vertices,
        edges,
        faces,
        neighbors,
        neighbor_table,
        cells,
        np.array(face_centers, dtype=np.float64),
        np.array(face_u_axes, dtype=np.float64),
        np.array(face_v_axes, dtype=np.float64),
    )

def create_atomic_system(vertices, edges, n_faces, rng):
    """Inicializa 1.256 microbolinhas em escala atômica (1.40 Å) com movimento infinito em 4D."""
    # 1. 16 átomos em órbita quase-periódica perpétua nos vértices
    n_v = len(vertices)
    v_phase_a = rng.uniform(0.0, TWO_PI, size=n_v)
    v_phase_b = rng.uniform(0.0, TWO_PI, size=n_v)
    v_omega_a = rng.uniform(3.2, 5.4, size=n_v)
    v_omega_b = v_omega_a * PHI
    v_dir_a = rng.normal(size=(n_v, 4))
    v_dir_a /= np.linalg.norm(v_dir_a, axis=1, keepdims=True)
    v_dir_b = rng.normal(size=(n_v, 4))
    v_dir_b /= np.linalg.norm(v_dir_b, axis=1, keepdims=True)

    # 2. 640 átomos (32 arestas × 20) em fluxo contínuo infinito pelo grafo 4D
    per_edge = 20
    e_v0, e_v1, e_t = [], [], []
    for i, j in edges:
        for k in range(per_edge):
            if k % 2 == 0:
                e_v0.append(i)
                e_v1.append(j)
            else:
                e_v0.append(j)
                e_v1.append(i)
            e_t.append((k + rng.uniform(0.0, 0.85)) / per_edge)
    e_v0 = np.array(e_v0, dtype=np.int32)
    e_v1 = np.array(e_v1, dtype=np.int32)
    e_t = np.array(e_t, dtype=np.float64) % 1.0
    e_speed = rng.uniform(0.14, 0.34, size=len(e_t))

    # 3. 600 átomos (24 faces × 25) em órbitas Lissajous irracionais (razão phi) nas faces
    per_face = 25
    f_idx = np.repeat(np.arange(n_faces, dtype=np.int32), per_face)
    n_f = len(f_idx)
    f_pu = rng.uniform(0.0, TWO_PI, size=n_f)
    f_pv = rng.uniform(0.0, TWO_PI, size=n_f)
    f_wu = rng.uniform(0.35, 0.95, size=n_f)
    f_wv = f_wu * PHI
    f_amp_u = rng.uniform(0.28, 0.88, size=n_f)
    f_amp_v = rng.uniform(0.28, 0.88, size=n_f)

    # Agitação quântica/ponto-zero perpétua (integrada mod 2pi para rodar infinitamente)
    n_total = n_v + len(e_t) + n_f
    jit_phase = rng.uniform(0.0, TWO_PI, size=n_total)
    jit_omega = rng.uniform(6.5, 14.5, size=n_total)
    jit_dir = rng.normal(size=(n_total, 4))
    jit_dir /= np.linalg.norm(jit_dir, axis=1, keepdims=True)

    return {
        "n_total": n_total,
        "v_phase_a": v_phase_a,
        "v_phase_b": v_phase_b,
        "v_omega_a": v_omega_a,
        "v_omega_b": v_omega_b,
        "v_dir_a": v_dir_a,
        "v_dir_b": v_dir_b,
        "e_v0": e_v0,
        "e_v1": e_v1,
        "e_t": e_t,
        "e_speed": e_speed,
        "f_idx": f_idx,
        "f_pu": f_pu,
        "f_pv": f_pv,
        "f_wu": f_wu,
        "f_wv": f_wv,
        "f_amp_u": f_amp_u,
        "f_amp_v": f_amp_v,
        "jit_phase": jit_phase,
        "jit_omega": jit_omega,
        "jit_dir": jit_dir,
    }

def make_checkerboard_background(width: int, height: int, tile: int = 20) -> pygame.Surface:
    """Fundo quadriculado padrão de transparência (útil no Linux/macOS ou conferência visual)."""
    y = (np.arange(height) // tile)[:, None]
    x = (np.arange(width) // tile)[None, :]
    pattern = ((x + y) & 1).astype(np.uint8)
    lum = np.where(pattern == 0, 232, 210).astype(np.uint8)
    rgb = np.stack([lum, lum, lum], axis=-1)
    return pygame.image.frombuffer(rgb.tobytes(), (width, height), "RGB").convert()

def make_studio_background(width: int, height: int) -> pygame.Surface:
    """Fundo branco de estúdio opcional (tecla B)."""
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    dist = np.clip(np.sqrt(((x - 0.50) / 0.68) ** 2 + ((y - 0.44) / 0.68) ** 2), 0.0, 1.0)
    lum = np.clip(255.0 - 24.0 * (dist ** 1.75), 220.0, 255.0).astype(np.uint8)
    rgb = np.stack([lum, lum, lum], axis=-1)
    return pygame.image.frombuffer(rgb.tobytes(), (width, height), "RGB").convert()

def make_atom_atlas(max_radius: int = 10, light_levels: int = 16):
    """Pré-renderiza sprites subvisuais (1..2 px) e ampliados no STM (3..10 px) com Blinn-Phong + Fresnel."""
    atlas = {}
    l1 = np.array([-0.46, 0.72, 0.52], dtype=np.float64)
    l1 /= np.linalg.norm(l1)
    h1 = l1 + np.array([0.0, 0.0, 1.0])
    h1 /= np.linalg.norm(h1)

    for r in range(1, max_radius + 1):
        size = r * 2 + 2
        lin = np.linspace(-1.0, 1.0, size, dtype=np.float64)
        u, v = np.meshgrid(lin, lin)
        r2 = u * u + v * v
        rad = np.sqrt(r2)
        mask = r2 <= 1.0

        nz = np.zeros_like(r2)
        nz[mask] = np.sqrt(np.maximum(0.0, 1.0 - r2[mask]))
        nx, ny = u, -v

        ndotl = np.clip(nx * l1[0] + ny * l1[1] + nz * l1[2], 0.0, 1.0)
        ndoth = np.clip(nx * h1[0] + ny * h1[1] + nz * h1[2], 0.0, 1.0)
        ndotv = np.clip(nz, 0.0, 1.0)
        fresnel = 0.05 + 0.95 * ((1.0 - ndotv) ** 3.2)

        alpha = np.clip((1.0 - rad) * (r * 1.4 + 0.9), 0.0, 1.0)
        alpha_u8 = (alpha * 255.0).astype(np.uint8)

        row = []
        for lvl in range(light_levels):
            exc = lvl / (light_levels - 1)
            albedo = 0.015 + 0.095 * exc
            diffuse = albedo * (0.28 + 1.25 * ndotl)
            spec = (0.12 + 0.85 * (exc ** 1.3)) * (ndoth ** (44.0 - 22.0 * exc))
            rim = (0.05 + 0.36 * exc) * fresnel
            lum = np.clip((diffuse + spec + rim) * 255.0, 0.0, 255.0).astype(np.uint8)

            rgba = np.zeros((size, size, 4), dtype=np.uint8)
            rgba[..., 0] = lum
            rgba[..., 1] = lum
            rgba[..., 2] = np.clip(lum.astype(np.int16) + int(2 + 12 * exc), 0, 255).astype(np.uint8)
            rgba[..., 3] = alpha_u8
            row.append(pygame.image.frombuffer(rgba.tobytes(), (size, size), "RGBA").convert_alpha())
        atlas[r] = row
    return atlas

def blur_alpha_2d(alpha_arr: np.ndarray, radius: int = 4, passes: int = 3) -> np.ndarray:
    """Desfoque gaussiano separável rápido para sombra suave em RGBA."""
    out = alpha_arr.astype(np.float32)
    k = 2 * radius + 1
    for _ in range(passes):
        pad = np.pad(out, ((radius, radius), (0, 0)), mode="edge")
        cs = np.zeros((pad.shape[0] + 1, pad.shape[1]), dtype=np.float32)
        cs[1:] = np.cumsum(pad, axis=0)
        out = (cs[k:] - cs[:-k]) / k

        pad = np.pad(out, ((0, 0), (radius, radius)), mode="edge")
        cs = np.zeros((pad.shape[0], pad.shape[1] + 1), dtype=np.float32)
        cs[:, 1:] = np.cumsum(pad, axis=1)
        out = (cs[:, k:] - cs[:, :-k]) / k
    return np.clip(out, 0.0, 255.0).astype(np.uint8)

def rotation_matrix_4d(axis1: int, axis2: int, angle: float) -> np.ndarray:
    """Matriz ortogonal exata em SO(4) no plano (axis1, axis2)."""
    mat = np.eye(4, dtype=np.float64)
    c, s = math.cos(angle), math.sin(angle)
    mat[axis1, axis1] = c
    mat[axis1, axis2] = -s
    mat[axis2, axis1] = s
    mat[axis2, axis2] = c
    return mat

def rotate_3d_x(points: np.ndarray, angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    out = points.copy()
    out[:, 1] = points[:, 1] * c - points[:, 2] * s
    out[:, 2] = points[:, 1] * s + points[:, 2] * c
    return out

def project_3d_to_2d(points_3d: np.ndarray, d3: float, focal: float, cx: float, cy: float):
    denom = np.maximum(0.45, d3 - points_3d[:, 2])
    z_factor = 1.0 / denom
    sx = cx + points_3d[:, 0] * z_factor * focal
    sy = cy - points_3d[:, 1] * z_factor * focal
    return np.column_stack((sx, sy)), z_factor

def draw_rgba_polygon(target: pygame.Surface, pts, rgba):
    """Composição alfa limpa em superfície SRCALPHA sem costuras duplas nas bordas."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    min_x = max(0, int(math.floor(min(xs))) - 1)
    max_x = min(target.get_width(), int(math.ceil(max(xs))) + 2)
    min_y = max(0, int(math.floor(min(ys))) - 1)
    max_y = min(target.get_height(), int(math.ceil(max(ys))) + 2)
    w, h = max_x - min_x, max_y - min_y
    if w <= 1 or h <= 1:
        return
    tmp = pygame.Surface((w, h), pygame.SRCALPHA)
    local_pts = [(p[0] - min_x, p[1] - min_y) for p in pts]
    pygame.draw.polygon(tmp, rgba, local_pts)
    target.blit(tmp, (min_x, min_y))

def draw_metal_strut_rgba(
    target: pygame.Surface,
    p1,
    p2,
    radius: float,
    depth_norm: float,
    energy: float,
    light_2d,
):
    """Renderiza haste cilíndrica em metal preto anodizado com brilho alinhado à luz ao vivo."""
    x1, y1 = float(p1[0]), float(p1[1])
    x2, y2 = float(p2[0]), float(p2[1])
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 0.5:
        return

    # Vetor normal perpendicular orientado para o feixe de luz atual
    nx, ny = -dy / length, dx / length
    mid_x, mid_y = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
    to_lx, to_ly = light_2d[0] - mid_x, light_2d[1] - mid_y
    if nx * to_lx + ny * to_ly < 0.0:
        nx, ny = -nx, -ny

    pad = int(math.ceil(radius)) + 3
    min_x = max(0, int(math.floor(min(x1, x2))) - pad)
    max_x = min(target.get_width(), int(math.ceil(max(x1, x2))) + pad)
    min_y = max(0, int(math.floor(min(y1, y2))) - pad)
    max_y = min(target.get_height(), int(math.ceil(max(y1, y2))) + pad)
    w, h = max_x - min_x, max_y - min_y
    if w <= 1 or h <= 1:
        return

    lx1, ly1 = x1 - min_x, y1 - min_y
    lx2, ly2 = x2 - min_x, y2 - min_y

    def quad(r_half: float, shift: float = 0.0):
        ox, oy = nx * shift, ny * shift
        px, py = nx * r_half, ny * r_half
        return [
            (lx1 + ox + px, ly1 + oy + py),
            (lx2 + ox + px, ly2 + oy + py),
            (lx2 + ox - px, ly2 + oy - py),
            (lx1 + ox - px, ly1 + oy - py),
        ]

    tmp = pygame.Surface((w, h), pygame.SRCALPHA)

    base = int(min(255, 7 + (1.0 - depth_norm) * 16 + energy * 155))
    mid = int(min(255, 19 + depth_norm * 14 + energy * 170))
    spec = int(min(255, 62 + depth_norm * 46 + energy * 145))

    pygame.draw.polygon(tmp, (base, base, min(255, base + 2), 255), quad(radius))
    pygame.draw.polygon(tmp, (mid, mid, min(255, mid + 3), 255), quad(radius * 0.60, shift=radius * 0.16))
    pygame.draw.polygon(tmp, (spec, spec, min(255, spec + 6), 255), quad(max(0.75, radius * 0.22), shift=radius * 0.34))

    r_cap = max(1, int(round(radius)))
    pygame.draw.circle(tmp, (base, base, min(255, base + 2), 255), (int(round(lx1)), int(round(ly1))), r_cap)
    pygame.draw.circle(tmp, (base, base, min(255, base + 2), 255), (int(round(lx2)), int(round(ly2))), r_cap)

    target.blit(tmp, (min_x, min_y))

def present_transparent_window(scene_rgba: pygame.Surface, screen: pygame.Surface):
    """Converte o buffer RGBA 32-bit para a janela transparente no Windows sem borda rosa."""
    rgb = pygame.surfarray.array3d(scene_rgba)
    alpha = pygame.surfarray.array_alpha(scene_rgba)

    # Limiar limpo: fundo e aura quase invisível viram transparência real da área de trabalho
    mask_transparent = alpha < 36

    # Proteção contra colisão acidental com a cor-chave
    key_hit = (
        (rgb[..., 0] == WIN_COLORKEY[0])
        & (rgb[..., 1] == WIN_COLORKEY[1])
        & (rgb[..., 2] == WIN_COLORKEY[2])
    )
    if np.any(key_hit):
        rgb[key_hit, 0] = 254

    rgb[mask_transparent] = WIN_COLORKEY
    pygame.surfarray.blit_array(screen, rgb)

def export_full_telemetry_json(
    filename,
    vertices,
    pts_4d,
    pts_3d,
    pts_2d,
    edges,
    faces,
    cells,
    rot_mat,
    angles,
    d4,
    d3,
    focal,
    len_4d,
    len_3d,
    light_3d_cam,
    at_photo_exc,
    at_disp_pos,
    at_irradiance,
    total_transitions,
):
    """Exporta todos os dados float64 do projeto walacejwb cubo protótipo para JSON."""
    det_r = float(np.linalg.det(rot_mat))
    ortho_err = float(np.linalg.norm(rot_mat.T @ rot_mat - np.eye(4), ord="fro"))

    face_areas_3d = []
    for f in faces:
        p0, p1, p2, p3 = pts_3d[f[0]], pts_3d[f[1]], pts_3d[f[2]], pts_3d[f[3]]
        area = 0.5 * (
            float(np.linalg.norm(np.cross(p1 - p0, p2 - p0)))
            + float(np.linalg.norm(np.cross(p2 - p0, p3 - p0)))
        )
        face_areas_3d.append(round(area, 10))

    payload = {
        "projeto": PROJECT_NAME,
        "invariantes_4d": {
            "policoro": "Tesseract {4,3,3}",
            "grupo_simetria": "B4",
            "aresta_a": 2.0,
            "vertices": 16,
            "arestas": 32,
            "faces": 24,
            "celulas_3d": 8,
            "caracteristica_euler": 0,
            "hipervolume_V4": 16.0,
            "hiperarea_S3": 64.0,
            "area_2d_A2": 96.0,
            "raio_circunscrito_R": 2.0,
            "inraio_r": 1.0,
            "angulo_diedro_graus": 90.0,
        },
        "escala_atomica_perpetua": {
            "referencia_atomo": "Carbono-12 (C-12)",
            "diametro_angstrom": ATOM_DIAMETER_ANGSTROM,
            "diametro_picometros": ATOM_DIAMETER_PM,
            "diametro_metros": ATOM_DIAMETER_M,
            "amostra_simulada_atomos": int(len(at_photo_exc)),
            "movimento": "Infinito (fluxo grafo 4D + Lissajous phi + ponto-zero mod 2pi)",
            "transicoes_vertices_acumuladas": int(total_transitions),
            "percentual_excitados_luz": round(float(np.mean(at_photo_exc > 0.12) * 100.0), 4),
            "irradiancia_pico_W_m2": round(float(np.max(at_irradiance) * 1200.0), 4),
            "deslocamento_fotomecanico_max_pm": round(float(np.max(np.abs(at_disp_pos)) * 180.0), 4),
            "posicao_luz_3d": [round(float(v), 6) for v in light_3d_cam],
        },
        "projecao": {
            "d4": round(d4, 10),
            "d3": round(d3, 10),
            "focal_px": round(focal, 6),
            "det_SO4": round(det_r, 15),
            "erro_ortogonalidade_frobenius": ortho_err,
            "rotacoes_graus": {k: round(math.degrees(v) % 360.0, 8) for k, v in angles.items()},
        },
        "matriz_SO4_float64": [[round(float(x), 12) for x in row] for row in rot_mat],
        "vertices": [
            {
                "id": f"V{i:02d}",
                "base_4d": [int(v) for v in vertices[i]],
                "rotacionado_4d": [round(float(v), 12) for v in pts_4d[i]],
                "projetado_3d": [round(float(v), 12) for v in pts_3d[i]],
                "projetado_2d_px": [round(float(pts_2d[i, 0]), 6), round(float(pts_2d[i, 1]), 6)],
            }
            for i in range(len(vertices))
        ],
        "arestas": [
            {
                "id": f"E{idx:02d}",
                "vertices": [f"V{i:02d}", f"V{j:02d}"],
                "L4D_exato": round(float(len_4d[idx]), 12),
                "L3D_projetado": round(float(len_3d[idx]), 12),
            }
            for idx, (i, j) in enumerate(edges)
        ],
        "areas_3d_24_faces": face_areas_3d,
        "celulas_3d": cells,
    }
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(PROJECT_NAME)
    clock = pygame.time.Clock()

    # Transparência nativa de janela no Windows + fallback limpo em outros sistemas
    win_trans = WindowsTransparencyBridge()
    # bg_mode: 0 = Transparente (Desktop no Windows / Checkerboard fora dele), 1 = Checkerboard, 2 = Estúdio Branco
    bg_mode = 0

    font_hdr = pygame.font.SysFont("consolas,dejavusansmono,monospace", 12, bold=True)
    font_mono = pygame.font.SysFont("consolas,dejavusansmono,monospace", 11)
    font_tiny = pygame.font.SysFont("consolas,dejavusansmono,monospace", 10, bold=True)

    rng = np.random.default_rng(137)
    (
        vertices,
        edges,
        faces,
        neighbors,
        neighbor_table,
        cells,
        face_centers,
        face_u_axes,
        face_v_axes,
    ) = create_tesseract_geometry()
    atoms = create_atomic_system(vertices, edges, len(faces), rng)
    n_atoms = atoms["n_total"]
    n_v = len(vertices)
    n_e = len(atoms["e_t"])

    edge_i = np.array([e[0] for e in edges], dtype=np.int32)
    edge_j = np.array([e[1] for e in edges], dtype=np.int32)
    face_idx_arr = np.array(faces, dtype=np.int32)

    # Buffers RGBA 32-bit reais (fundo transparente)
    scene_rgba = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    fx_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    checker_bg = make_checkerboard_background(WIDTH, HEIGHT)
    studio_bg = make_studio_background(WIDTH, HEIGHT)

    light_levels = 16
    atom_atlas = make_atom_atlas(max_radius=10, light_levels=light_levels)

    # Sombra gaussiana suave em 1/3 da resolução
    sh_scale = 3
    sw, sh = WIDTH // sh_scale, HEIGHT // sh_scale
    shadow_small = pygame.Surface((sw, sh), pygame.SRCALPHA)

    # Rotações 4D mantidas em [0, 2pi) para estabilidade infinita
    angles = {"XW": 0.42, "YW": 0.18, "ZW": 0.68, "XY": 0.10, "XZ": 0.54, "YZ": 0.24}
    camera_pitch = 0.29
    vel = {"XW": 0.0, "YW": 0.0, "ZW": 0.0, "XZ": 0.0, "pitch": 0.0}

    # Física elástica de toque + física fotomecânica atômica
    pulse_pos = 0.0
    pulse_vel = 0.0
    touch_glow = 0.0
    vertex_energy = np.zeros(n_v, dtype=np.float64)
    selected_vertex = 0
    ripples = []

    at_photo_exc = np.zeros(n_atoms, dtype=np.float64)
    at_disp_pos = np.zeros(n_atoms, dtype=np.float64)
    at_disp_vel = np.zeros(n_atoms, dtype=np.float64)
    prev_at_2d = None
    total_transitions = 0

    d4_base = 3.20
    d3_base = 5.20
    cx, cy = WIDTH * 0.50, HEIGHT * 0.48
    base_focal = min(WIDTH, HEIGHT) * 1.38
    floor_y = -2.18

    # Fonte de luz interativa
    auto_light = False
    light_power = 1.10
    light_screen_pos = [WIDTH * 0.36, HEIGHT * 0.30]
    light_orbit_phase = 0.0

    paused_cube = False
    solid_opaque = False
    stm_microscope = False
    show_hud = True
    data_mode = 0  # 0: Completo+Atômico | 1: 16 Vértices | 2: Dinâmica Atômica & 32 Arestas
    show_vertex_tags = False

    export_json_req = False
    export_png_req = False
    banner_text = ""
    banner_timer = 0.0

    # Toque e mouse
    active_fingers = {}
    prev_pinch_dist = None
    mouse_down = False
    last_mouse = (0, 0)
    last_tap_ms = 0
    pts_2d = np.full((n_v, 2), [cx, cy], dtype=np.float64)

    # Tipos fixos para a fila unificada Z-sorted (24 faces + 32 arestas + 1256 átomos)
    type_all = np.concatenate([
        np.zeros(len(faces), dtype=np.int8),
        np.ones(len(edges), dtype=np.int8),
        np.full(n_atoms, 2, dtype=np.int8),
    ])
    idx_all = np.concatenate([
        np.arange(len(faces), dtype=np.int32),
        np.arange(len(edges), dtype=np.int32),
        np.arange(n_atoms, dtype=np.int32),
    ])

    def trigger_touch_reaction(tx: float, ty: float, strength: float = 1.0):
        nonlocal pulse_vel, touch_glow, selected_vertex, last_tap_ms, data_mode
        now = pygame.time.get_ticks()
        if now - last_tap_ms < 300:
            data_mode = (data_mode + 1) % 3
            last_tap_ms = 0
        else:
            last_tap_ms = now

        ripples.append({"x": tx, "y": ty, "r": 8.0, "alpha": 225.0})

        dists = np.hypot(pts_2d[:, 0] - tx, pts_2d[:, 1] - ty)
        nearest = int(np.argmin(dists))
        min_dist = float(dists[nearest])

        cube_center = pts_2d.mean(axis=0)
        dx = (tx - cube_center[0]) / (WIDTH * 0.25)
        dy = (ty - cube_center[1]) / (HEIGHT * 0.25)

        if min_dist < 310.0:
            selected_vertex = nearest
            pulse_vel += 4.1 * strength
            touch_glow = 1.0

            vertex_energy[nearest] = 1.0
            for nb in neighbors[nearest]:
                vertex_energy[nb] = max(vertex_energy[nb], 0.68)

            vel["XZ"] += dx * 2.2 * strength
            vel["pitch"] += dy * 1.3 * strength
            vel["XW"] += (dx - dy) * 2.0 * strength
            vel["ZW"] += (dx + dy) * 1.6 * strength

    def apply_drag(dx: float, dy: float):
        nonlocal camera_pitch, touch_glow
        angles["XZ"] = (angles["XZ"] + dx * 0.0080) % TWO_PI
        camera_pitch = max(-1.12, min(1.12, camera_pitch + dy * 0.0080))
        angles["XW"] = (angles["XW"] + dx * 0.0048) % TWO_PI
        angles["YW"] = (angles["YW"] + dy * 0.0048) % TWO_PI

        vel["XZ"] = dx * 0.13
        vel["pitch"] = dy * 0.075
        vel["XW"] = dx * 0.095
        vel["YW"] = dy * 0.075
        touch_glow = min(1.0, touch_glow + 0.07)

    while True:
        dt = min(0.05, clock.tick(FPS) / 1000.0)
        if banner_timer > 0.0:
            banner_timer = max(0.0, banner_timer - dt)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                elif event.key == pygame.K_SPACE:
                    paused_cube = not paused_cube
                elif event.key == pygame.K_d:
                    data_mode = (data_mode + 1) % 3
                elif event.key == pygame.K_h:
                    show_hud = not show_hud
                elif event.key == pygame.K_b:
                    bg_mode = (bg_mode + 1) % 3
                elif event.key == pygame.K_f:
                    auto_light = not auto_light
                elif event.key == pygame.K_z:
                    stm_microscope = not stm_microscope
                elif event.key == pygame.K_m:
                    solid_opaque = not solid_opaque
                elif event.key == pygame.K_t:
                    show_vertex_tags = not show_vertex_tags
                elif event.key == pygame.K_q:
                    d4_base = max(2.65, d4_base - 0.12)
                elif event.key == pygame.K_e:
                    d4_base = min(6.00, d4_base + 0.12)
                elif event.key == pygame.K_LEFTBRACKET:
                    light_power = max(0.25, light_power - 0.15)
                elif event.key == pygame.K_RIGHTBRACKET:
                    light_power = min(2.20, light_power + 0.15)
                elif event.key == pygame.K_s:
                    export_json_req = True
                elif event.key == pygame.K_p:
                    export_png_req = True
                elif event.key == pygame.K_r:
                    angles = {"XW": 0.42, "YW": 0.18, "ZW": 0.68, "XY": 0.10, "XZ": 0.54, "YZ": 0.24}
                    vel = {"XW": 0.0, "YW": 0.0, "ZW": 0.0, "XZ": 0.0, "pitch": 0.0}
                    camera_pitch, d4_base, d3_base, light_power = 0.29, 3.20, 5.20, 1.10

            # Multi-touch nativo
            elif event.type == pygame.FINGERDOWN:
                fx, fy = event.x * WIDTH, event.y * HEIGHT
                active_fingers[event.finger_id] = (fx, fy)
                if not auto_light:
                    light_screen_pos = [fx, fy]
                if len(active_fingers) == 1:
                    trigger_touch_reaction(fx, fy, strength=1.0)
                elif len(active_fingers) == 2:
                    p1, p2 = list(active_fingers.values())
                    prev_pinch_dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])

            elif event.type == pygame.FINGERMOTION:
                fx, fy = event.x * WIDTH, event.y * HEIGHT
                active_fingers[event.finger_id] = (fx, fy)
                if not auto_light:
                    light_screen_pos = [fx, fy]
                if len(active_fingers) == 1:
                    apply_drag(event.dx * WIDTH, event.dy * HEIGHT)
                elif len(active_fingers) == 2:
                    p1, p2 = list(active_fingers.values())
                    cur_dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                    if prev_pinch_dist is not None:
                        delta = (cur_dist - prev_pinch_dist) * 0.011
                        d3_base = max(3.60, min(8.60, d3_base - delta))
                        d4_base = max(2.65, min(5.80, d4_base - delta * 0.28))
                    prev_pinch_dist = cur_dist

            elif event.type == pygame.FINGERUP:
                active_fingers.pop(event.finger_id, None)
                if len(active_fingers) < 2:
                    prev_pinch_dist = None

            # Mouse (sem duplicar toque nem zoom)
            elif event.type == pygame.MOUSEWHEEL:
                d3_base = max(3.60, min(8.60, d3_base - event.y * 0.24))

            elif event.type == pygame.MOUSEBUTTONDOWN and not getattr(event, "touch", False):
                if event.button == 1:
                    mouse_down = True
                    last_mouse = event.pos
                    if not auto_light:
                        light_screen_pos = [float(event.pos[0]), float(event.pos[1])]
                    trigger_touch_reaction(float(event.pos[0]), float(event.pos[1]), strength=1.0)

            elif event.type == pygame.MOUSEBUTTONUP and not getattr(event, "touch", False):
                if event.button == 1:
                    mouse_down = False

            elif event.type == pygame.MOUSEMOTION and not getattr(event, "touch", False):
                mx, my = event.pos
                if not auto_light:
                    light_screen_pos = [float(mx), float(my)]
                if mouse_down:
                    apply_drag(mx - last_mouse[0], my - last_mouse[1])
                    last_mouse = (mx, my)

        # No modo janela transparente no Windows, acompanha o mouse mesmo sobre área transparente
        if not auto_light and bg_mode == 0 and win_trans.active:
            cur = win_trans.get_client_cursor()
            if cur is not None and 0.0 <= cur[0] <= WIDTH and 0.0 <= cur[1] <= HEIGHT:
                light_screen_pos = [cur[0], cur[1]]

        # === POSIÇÃO DINÂMICA DA LUZ ===
        if auto_light:
            light_orbit_phase = (light_orbit_phase + dt * 0.85) % (TWO_PI * 100.0)
            lx_px = cx + math.cos(light_orbit_phase) * 260.0
            ly_px = cy + math.sin(light_orbit_phase * PHI * 0.82) * 200.0 - 35.0
            light_screen_pos = [lx_px, ly_px]

        lx_norm = (light_screen_pos[0] - cx) / (WIDTH * 0.30)
        ly_norm = -(light_screen_pos[1] - cy) / (HEIGHT * 0.30)
        light_target_cam = np.array([lx_norm * 1.15, ly_norm * 1.15, 0.35], dtype=np.float64)
        light_3d_cam = np.array([lx_norm * 2.1, ly_norm * 2.0 + 1.4, 4.15], dtype=np.float64)

        # === FÍSICA ELÁSTICA DE TOQUE + INÉRCIA ===
        pulse_acc = -48.0 * pulse_pos - 6.4 * pulse_vel
        pulse_vel += pulse_acc * dt
        pulse_pos += pulse_vel * dt

        friction = math.exp(-2.7 * dt)
        for k in vel:
            vel[k] *= friction
        touch_glow *= math.exp(-3.1 * dt)
        vertex_energy *= math.exp(-2.9 * dt)

        spin = 0.0 if paused_cube else 1.0
        angles["XW"] = (angles["XW"] + (0.36 * spin + vel["XW"]) * dt) % TWO_PI
        angles["YW"] = (angles["YW"] + (0.14 * spin + vel["YW"]) * dt) % TWO_PI
        angles["ZW"] = (angles["ZW"] + (0.26 * spin + vel["ZW"]) * dt) % TWO_PI
        angles["XZ"] = (angles["XZ"] + (0.13 * spin + vel["XZ"]) * dt) % TWO_PI
        camera_pitch = max(-1.12, min(1.12, camera_pitch + vel["pitch"] * dt))

        # Proteção matemática: max(|w|) = 2.0 -> d4 >= 2.55 evita explosão perspectiva
        d4 = max(2.55, d4_base - pulse_pos * 0.36)
        d3 = d3_base
        focal = base_focal * (1.0 + pulse_pos * 0.12)

        # === 1. MATRIZ SO(4) E PROJEÇÃO DOS 16 VÉRTICES ===
        rot_mat = (
            rotation_matrix_4d(0, 1, angles["XY"])
            @ rotation_matrix_4d(0, 2, angles["XZ"])
            @ rotation_matrix_4d(1, 2, angles["YZ"])
            @ rotation_matrix_4d(0, 3, angles["XW"])
            @ rotation_matrix_4d(1, 3, angles["YW"])
            @ rotation_matrix_4d(2, 3, angles["ZW"])
        )
        pts_4d = vertices @ rot_mat.T
        w_vals = pts_4d[:, 3]
        w_scale = 2.0 / np.maximum(0.45, d4 - w_vals)
        pts_3d = pts_4d[:, :3] * w_scale[:, None]
        pts_3d_cam = rotate_3d_x(pts_3d, camera_pitch)
        pts_2d, z_factors = project_3d_to_2d(pts_3d_cam, d3, focal, cx, cy)

        det_r = float(np.linalg.det(rot_mat))
        ortho_err = float(np.linalg.norm(rot_mat.T @ rot_mat - np.eye(4), ord="fro"))
        len_4d = np.linalg.norm(pts_4d[edge_i] - pts_4d[edge_j], axis=1)
        len_3d = np.linalg.norm(pts_3d[edge_i] - pts_3d[edge_j], axis=1)

        # === 2. MOVIMENTO INFINITO PERPÉTUO DOS 1.256 ÁTOMOS ===
        exc_v = at_photo_exc[:n_v]
        atoms["v_phase_a"] = (atoms["v_phase_a"] + atoms["v_omega_a"] * (1.0 + 2.2 * exc_v) * dt) % TWO_PI
        atoms["v_phase_b"] = (atoms["v_phase_b"] + atoms["v_omega_b"] * (1.0 + 2.2 * exc_v) * dt) % TWO_PI
        v_local_4d = (
            vertices
            + atoms["v_dir_a"] * (np.sin(atoms["v_phase_a"]) * (0.018 + 0.032 * exc_v))[:, None]
            + atoms["v_dir_b"] * (np.cos(atoms["v_phase_b"]) * (0.018 + 0.032 * exc_v))[:, None]
        )

        exc_e = at_photo_exc[n_v : n_v + n_e]
        atoms["e_t"] += atoms["e_speed"] * (1.0 + 2.6 * exc_e + 0.8 * touch_glow) * dt
        crossed = np.where(atoms["e_t"] >= 1.0)[0]
        if len(crossed) > 0:
            total_transitions += len(crossed)
            for idx in crossed:
                old_v0 = int(atoms["e_v0"][idx])
                cur_v1 = int(atoms["e_v1"][idx])
                cand = neighbor_table[cur_v1]
                opts = cand[cand != old_v0]
                atoms["e_v0"][idx] = cur_v1
                atoms["e_v1"][idx] = int(opts[int(rng.integers(0, len(opts)))])
                atoms["e_t"][idx] %= 1.0

        t_col = atoms["e_t"][:, None]
        e_local_4d = vertices[atoms["e_v0"]] * (1.0 - t_col) + vertices[atoms["e_v1"]] * t_col

        exc_f = at_photo_exc[n_v + n_e :]
        f_boost = 1.0 + 2.4 * exc_f + 0.6 * touch_glow
        atoms["f_pu"] = (atoms["f_pu"] + atoms["f_wu"] * f_boost * dt) % TWO_PI
        atoms["f_pv"] = (atoms["f_pv"] + atoms["f_wv"] * f_boost * dt) % TWO_PI
        fi = atoms["f_idx"]
        f_local_4d = (
            face_centers[fi]
            + (atoms["f_amp_u"] * np.sin(atoms["f_pu"]))[:, None] * face_u_axes[fi]
            + (atoms["f_amp_v"] * np.sin(atoms["f_pv"]))[:, None] * face_v_axes[fi]
        )

        atoms["jit_phase"] = (atoms["jit_phase"] + atoms["jit_omega"] * (1.0 + 3.5 * at_photo_exc) * dt) % TWO_PI
        jit_amp = 0.008 + 0.042 * at_photo_exc + 0.018 * touch_glow
        at_local_4d = np.vstack((v_local_4d, e_local_4d, f_local_4d)) + atoms["jit_dir"] * (
            np.sin(atoms["jit_phase"]) * jit_amp
        )[:, None]

        at_4d = at_local_4d @ rot_mat.T
        at_4d_norm = np.maximum(1e-9, np.linalg.norm(at_4d, axis=1, keepdims=True))
        at_4d_disp = at_4d + (at_4d / at_4d_norm) * at_disp_pos[:, None]

        at_w_scale = 2.0 / np.maximum(0.45, d4 - at_4d_disp[:, 3])
        at_3d = at_4d_disp[:, :3] * at_w_scale[:, None]
        at_3d_cam = rotate_3d_x(at_3d, camera_pitch)
        at_2d, at_zf = project_3d_to_2d(at_3d_cam, d3, focal, cx, cy)

        # === 3. REAÇÃO FÍSICA DOS ÁTOMOS AO CONTATO COM A LUZ ===
        at_n3 = at_3d_cam / np.maximum(1e-9, np.linalg.norm(at_3d_cam, axis=1, keepdims=True))
        to_light = light_3d_cam[None, :] - at_3d_cam
        dist_l = np.linalg.norm(to_light, axis=1)
        l_dir = to_light / np.maximum(1e-9, dist_l[:, None])

        beam_vec = light_target_cam - light_3d_cam
        beam_vec /= max(1e-9, float(np.linalg.norm(beam_vec)))
        cos_spot = np.sum((-l_dir) * beam_vec[None, :], axis=1)
        spot_mask = np.clip((cos_spot - 0.87) / 0.13, 0.0, 1.0) ** 1.65

        atten = 1.0 / (1.0 + 0.038 * dist_l * dist_l)
        ndotl = np.clip(np.sum(at_n3 * l_dir, axis=1), 0.0, 1.0)
        cam_vec = np.array([0.0, 0.0, d3], dtype=np.float64)[None, :] - at_3d_cam
        cam_vec /= np.maximum(1e-9, np.linalg.norm(cam_vec, axis=1, keepdims=True))
        half_v = l_dir + cam_vec
        half_v /= np.maximum(1e-9, np.linalg.norm(half_v, axis=1, keepdims=True))
        ndoth = np.clip(np.sum(at_n3 * half_v, axis=1), 0.0, 1.0)

        at_irradiance = np.clip(
            spot_mask * atten * (0.45 + 1.25 * ndotl + 1.20 * (ndoth ** 18.0)) * light_power,
            0.0,
            1.0,
        )

        at_photo_exc += (at_irradiance - at_photo_exc) * min(1.0, 9.5 * dt)
        quantum_ripple = np.sin(atoms["jit_phase"] * 2.0) * 0.025 * at_photo_exc
        target_disp = at_photo_exc * 0.095 + quantum_ripple
        at_acc = 72.0 * (target_disp - at_disp_pos) - 9.4 * at_disp_vel
        at_disp_vel += at_acc * dt
        at_disp_pos += at_disp_vel * dt

        if export_json_req:
            export_full_telemetry_json(
                "walacejwb_cubo_prototipo_dados.json",
                vertices,
                pts_4d,
                pts_3d,
                pts_2d,
                edges,
                faces,
                cells,
                rot_mat,
                angles,
                d4,
                d3,
                focal,
                len_4d,
                len_3d,
                light_3d_cam,
                at_photo_exc,
                at_disp_pos,
                at_irradiance,
                total_transitions,
            )
            export_json_req = False
            banner_text = "JSON float64 salvo: walacejwb_cubo_prototipo_dados.json"
            banner_timer = 3.0

        # === 4. INÍCIO DA COMPOSIÇÃO EM RGBA 32-BIT (FUNDO 100% TRANSPARENTE) ===
        scene_rgba.fill((0, 0, 0, 0))

        # Sombra gaussiana suave (visível no PNG transparente, checkerboard e estúdio)
        if not (bg_mode == 0 and win_trans.active):
            light_world_sh = np.array([light_3d_cam[0] * 1.4, 6.2, light_3d_cam[2] * 0.65], dtype=np.float64)
            safe_py = np.minimum(pts_3d[:, 1], light_world_sh[1] - 0.6)
            t_sh = (floor_y - light_world_sh[1]) / (safe_py - light_world_sh[1])
            shadow_3d = light_world_sh[None, :] + t_sh[:, None] * (pts_3d - light_world_sh[None, :])
            shadow_3d[:, 1] = floor_y
            shadow_2d, _ = project_3d_to_2d(rotate_3d_x(shadow_3d, camera_pitch), d3, focal, cx, cy)

            shadow_small.fill((0, 0, 0, 0))
            sh_pts_small = shadow_2d / sh_scale
            for face in faces:
                poly_s = [(int(round(sh_pts_small[idx, 0])), int(round(sh_pts_small[idx, 1]))) for idx in face]
                pygame.draw.polygon(shadow_small, (0, 0, 0, 17), poly_s)
            for i, j in edges:
                p1 = (int(round(sh_pts_small[i, 0])), int(round(sh_pts_small[i, 1])))
                p2 = (int(round(sh_pts_small[j, 0])), int(round(sh_pts_small[j, 1])))
                pygame.draw.line(shadow_small, (0, 0, 0, 36), p1, p2, 3)

            alpha_view = pygame.surfarray.pixels_alpha(shadow_small)
            alpha_view[:] = blur_alpha_2d(alpha_view, radius=4, passes=3)
            del alpha_view
            scene_rgba.blit(pygame.transform.smoothscale(shadow_small, (WIDTH, HEIGHT)), (0, 0))

        # === 5. RENDERIZAÇÃO UNIFICADA Z-SORTED (FACES + HASTES + 1.256 ÁTOMOS) ===
        face_z = pts_3d_cam[face_idx_arr, 2].mean(axis=1)
        edge_z = 0.5 * (pts_3d_cam[edge_i, 2] + pts_3d_cam[edge_j, 2]) + 0.002
        atom_z = at_3d_cam[:, 2] + 0.004

        z_all = np.concatenate([face_z, edge_z, atom_z])
        draw_order = np.argsort(z_all, kind="mergesort")

        # Pré-cálculo dos sprites atômicos subvisuais (1..2 px -> imperceptíveis a olho nu)
        at_depth = np.clip((at_3d_cam[:, 2] + 1.9) / 3.8, 0.0, 1.0)
        at_r_sub = np.where(at_photo_exc > 0.42, 2, 1).astype(np.int32)
        at_shine = np.clip(
            0.06 * at_depth + 0.58 * at_photo_exc + 0.90 * (ndoth ** 18.0) * spot_mask * light_power,
            0.0,
            1.0,
        )
        at_shine[:n_v] = np.maximum(at_shine[:n_v], vertex_energy)
        at_bins = np.clip((at_shine * (light_levels - 1)).astype(np.int32), 0, light_levels - 1)
        ax_2d = at_2d[:, 0]
        ay_2d = at_2d[:, 1]

        cam_pos = np.array([0.0, 0.0, d3], dtype=np.float64)
        atom_batch = []

        for item in draw_order:
            kind = int(type_all[item])
            idx = int(idx_all[item])

            if kind == 2:
                xk, yk = ax_2d[idx], ay_2d[idx]
                if -10.0 <= xk <= WIDTH + 10.0 and -10.0 <= yk <= HEIGHT + 10.0:
                    rk = int(at_r_sub[idx])
                    bk = int(at_bins[idx])
                    half = rk + 1
                    atom_batch.append((atom_atlas[rk][bk], (int(xk) - half, int(yk) - half)))
                continue

            if atom_batch:
                scene_rgba.blits(atom_batch, doreturn=False)
                atom_batch.clear()

            if kind == 0:
                face = faces[idx]
                p0, p1, p2 = pts_3d_cam[face[0]], pts_3d_cam[face[1]], pts_3d_cam[face[2]]
                center_f = 0.25 * (p0 + p1 + p2 + pts_3d_cam[face[3]])
                normal = np.cross(p1 - p0, p2 - p0)
                n_len = float(np.linalg.norm(normal))
                if n_len > 1e-9:
                    normal /= n_len
                    view_vec = cam_pos - center_f
                    view_vec /= np.linalg.norm(view_vec)
                    if float(np.dot(normal, view_vec)) < 0.0:
                        normal = -normal
                    l_f = light_3d_cam - center_f
                    l_f /= max(1e-9, float(np.linalg.norm(l_f)))
                    ndotl_f = max(0.0, float(np.dot(normal, l_f)))
                    ndotv_f = max(0.0, float(np.dot(normal, view_vec)))
                    h_f = l_f + view_vec
                    h_len = float(np.linalg.norm(h_f))
                    ndoth_f = max(0.0, float(np.dot(normal, h_f / h_len))) if h_len > 1e-9 else 0.0
                    fresnel = 0.04 + 0.96 * ((1.0 - ndotv_f) ** 4.0)
                else:
                    ndotl_f, ndoth_f, fresnel = 0.15, 0.0, 0.1

                face_e = max(float(vertex_energy[v_i]) for v_i in face)
                lum = 3.0 + 10.0 * ndotl_f + 26.0 * (ndoth_f ** 30.0) * light_power + 22.0 * fresnel + 26.0 * face_e
                tone = int(min(255.0, lum))
                poly_2d = [(float(pts_2d[v_i, 0]), float(pts_2d[v_i, 1])) for v_i in face]

                if solid_opaque:
                    draw_rgba_polygon(scene_rgba, poly_2d, (tone, tone, min(255, tone + 2), 255))
                else:
                    alpha_f = int(min(234.0, 118.0 + 58.0 * fresnel + 38.0 * face_e))
                    draw_rgba_polygon(scene_rgba, poly_2d, (tone, tone, min(255, tone + 2), alpha_f))

            else:
                i, j = edges[idx]
                avg_z = float(0.5 * (pts_3d_cam[i, 2] + pts_3d_cam[j, 2]))
                avg_zf = float(0.5 * (z_factors[i] + z_factors[j]))
                depth_norm = float(np.clip((avg_z + 1.9) / 3.8, 0.0, 1.0))
                e_energy = min(1.0, float(vertex_energy[i] + vertex_energy[j]) * 0.65)
                draw_metal_strut_rgba(
                    scene_rgba,
                    pts_2d[i],
                    pts_2d[j],
                    max(1.8, avg_zf * 18.0),
                    depth_norm,
                    e_energy,
                    light_screen_pos,
                )

        if atom_batch:
            scene_rgba.blits(atom_batch, doreturn=False)
            atom_batch.clear()

        # Anel de seleção e etiquetas opcionais dos vértices
        sv_px = (int(round(pts_2d[selected_vertex, 0])), int(round(pts_2d[selected_vertex, 1])))
        pygame.draw.circle(scene_rgba, (255, 255, 255, 235), sv_px, 6, 1)
        if show_vertex_tags:
            for idx in range(n_v):
                px, py = int(round(pts_2d[idx, 0])), int(round(pts_2d[idx, 1]))
                is_sel = idx == selected_vertex
                tag_col = (255, 255, 255) if (is_sel or vertex_energy[idx] > 0.2) else (200, 200, 200)
                tag_surf = font_tiny.render(f"V{idx:02d}", True, tag_col)
                bg_r = tag_surf.get_rect(center=(px, py - 11))
                pygame.draw.rect(scene_rgba, (10, 10, 12, 225), bg_r.inflate(4, 2), border_radius=3)
                scene_rgba.blit(tag_surf, bg_r)

        # === 6. DADOS EXTREMAMENTE PRECISOS DENTRO DO CUBO ===
        cube_cx = float(pts_2d[:, 0].mean())
        cube_cy = float(pts_2d[:, 1].mean())
        w_min, w_max = float(w_vals.min()), float(w_vals.max())
        fov_deg = 2.0 * math.degrees(math.atan((HEIGHT * 0.5) / focal))

        excited_pct = float(np.mean(at_photo_exc > 0.12) * 100.0)
        irr_peak = float(np.max(at_irradiance) * 1200.0)
        disp_max_pm = float(np.max(np.abs(at_disp_pos)) * 180.0)

        if show_hud:
            if data_mode == 0:
                sv = selected_vertex
                bx, by, bz, bw = [int(v) for v in vertices[sv]]
                x4, y4, z4, w4 = pts_4d[sv]
                x3, y3, z3 = pts_3d[sv]
                u2, v2 = pts_2d[sv]
                deg = {k: math.degrees(v) % 360.0 for k, v in angles.items()}

                rows = [
                    ("hdr",  "WALACEJWB CUBO PROTOTIPO · {4,3,3} · B4"),
                    ("mono", f"a=2.0000  V4=16.0  S3=64.0  A2=96.0  R=2.0  chi=0"),
                    ("mono", f"ATOMOS:{n_atoms} Ø{ATOM_DIAMETER_ANGSTROM:.2f}Å ({ATOM_DIAMETER_PM:.0f}pm) · MOVIMENTO: INF"),
                    ("mono", f"LUZ:{irr_peak:6.1f}W/m² · Exc:{excited_pct:4.1f}% · dr:{disp_max_pm:5.1f}pm · Flx:{total_transitions}"),
                    ("mono", f"d4={d4:.4f}  d3={d3:.4f}  FOV={fov_deg:5.2f}°  W:[{w_min:+.3f},{w_max:+.3f}]"),
                    ("mono", f"XW:{deg['XW']:6.2f}°  YW:{deg['YW']:6.2f}°  ZW:{deg['ZW']:6.2f}°"),
                    ("mono", f"XY:{deg['XY']:6.2f}°  XZ:{deg['XZ']:6.2f}°  YZ:{deg['YZ']:6.2f}°"),
                    ("hdr",  f"MATRIZ SO(4) · det={det_r:.6f} · ||R^T*R-I||={ortho_err:.1e}"),
                ]
                for r in rot_mat:
                    rows.append(("mono", "[ " + "  ".join(f"{val:+7.4f}" for val in r) + " ]"))
                rows.extend([
                    ("hdr",  f"TOQUE V{sv:02d} ({bx:+d},{by:+d},{bz:+d},{bw:+d}) · fw={w_scale[sv]:.4f}"),
                    ("mono", f"4D:({x4:+.4f},{y4:+.4f},{z4:+.4f},{w4:+.4f})"),
                    ("mono", f"3D:({x3:+.4f},{y3:+.4f},{z3:+.4f}) -> 2D:({u2:6.2f},{v2:6.2f})"),
                ])

            elif data_mode == 1:
                rows = [("hdr", f"WALACEJWB CUBO PROTOTIPO · 16 VERTICES (W -> 2D PX)")]
                for r_idx in range(8):
                    a_i, b_i = r_idx, r_idx + 8
                    rows.append((
                        "mono",
                        f"V{a_i:02d} w{pts_4d[a_i,3]:+.2f} ({pts_2d[a_i,0]:5.1f},{pts_2d[a_i,1]:5.1f}) | "
                        f"V{b_i:02d} w{pts_4d[b_i,3]:+.2f} ({pts_2d[b_i,0]:5.1f},{pts_2d[b_i,1]:5.1f})",
                    ))
                rows.append(("hdr", f"V{selected_vertex:02d} ATIVO · {n_atoms} ATOMOS Ø1.40Å · Exc:{excited_pct:4.1f}%"))

            else:
                sv = selected_vertex
                err_4d = float(np.max(np.abs(len_4d - 2.0)))
                irr_avg = float(np.mean(at_irradiance) * 1200.0)
                rows = [
                    ("hdr",  "WALACEJWB CUBO PROTOTIPO · DINAMICA ATOMICA (C-12)"),
                    ("mono", f"Amostra:{n_atoms} atomos (16V + 640 fluxo 4D + 600 Lissajous phi)"),
                    ("mono", f"Transicoes 4D:{total_transitions} · Irrad Med:{irr_avg:5.1f}W/m² · Pico:{irr_peak:6.1f}W/m²"),
                    ("mono", f"Excitados:{excited_pct:4.1f}% · dr Max:{disp_max_pm:5.1f}pm · Erro L4D:{err_4d:.1e}"),
                    ("mono", f"Luz 3D: ({light_3d_cam[0]:+.2f}, {light_3d_cam[1]:+.2f}, {light_3d_cam[2]:+.2f}) · Pot:{light_power:.2f}x"),
                    ("hdr",  f"4 ARESTAS CONECTADAS A V{sv:02d} NA 4ª DIMENSAO:"),
                ]
                for nb in neighbors[sv]:
                    d4_e = float(np.linalg.norm(pts_4d[sv] - pts_4d[nb]))
                    d3_e = float(np.linalg.norm(pts_3d[sv] - pts_3d[nb]))
                    ax_name = "XYZW"[int(np.argmax(np.abs(vertices[sv] - vertices[nb])))]
                    rows.append((
                        "mono",
                        f"V{sv:02d}-V{nb:02d} [{ax_name}]  L4D={d4_e:.5f}  L3D={d3_e:.5f} ({d3_e/d4_e:.3f}x)",
                    ))
                rows.append(("mono", "[Z]: STM 10^8x | [P]: PNG Transparente | [B]: Fundo"))

            rendered = []
            max_w = 0
            total_h = 0
            for kind_r, text in rows:
                fnt = font_hdr if kind_r == "hdr" else font_mono
                col = (255, 255, 255) if kind_r == "hdr" else (216, 218, 222)
                s_row = fnt.render(text, True, col)
                rendered.append(s_row)
                max_w = max(max_w, s_row.get_width())
                total_h += s_row.get_height() + 3

            pad_x, pad_y = 12, 9
            hud_w, hud_h = max_w + pad_x * 2, total_h + pad_y * 2
            hud_x = int(cube_cx - hud_w * 0.5)
            hud_y = int(cube_cy - hud_h * 0.5)

            pygame.draw.line(scene_rgba, (215, 215, 215, 190), sv_px, (int(cube_cx), int(cube_cy)), 1)

            hud_surf = pygame.Surface((hud_w, hud_h), pygame.SRCALPHA)
            border_v = int(min(255, 92 + touch_glow * 140 + (irr_peak / 1200.0) * 55))
            pygame.draw.rect(hud_surf, (6, 6, 8, 212), (0, 0, hud_w, hud_h), border_radius=8)
            pygame.draw.rect(hud_surf, (border_v, border_v, border_v, 230), (0, 0, hud_w, hud_h), 1, border_radius=8)

            cur_y = pad_y
            for s_row in rendered:
                hud_surf.blit(s_row, ((hud_w - s_row.get_width()) // 2, cur_y))
                cur_y += s_row.get_height() + 3
            scene_rgba.blit(hud_surf, (hud_x, hud_y))

        # === 7. INDICADOR DA LUZ + ONDAS DE TOQUE ===
        fx_layer.fill((0, 0, 0, 0))
        lx_i, ly_i = int(round(light_screen_pos[0])), int(round(light_screen_pos[1]))
        if not (bg_mode == 0 and win_trans.active):
            for rad_g, alp_g in ((54, 14), (30, 24), (15, 42)):
                pygame.draw.circle(fx_layer, (255, 252, 240, alp_g), (lx_i, ly_i), rad_g)
        pygame.draw.circle(fx_layer, (180, 180, 180, 160), (lx_i, ly_i), 12, 1)

        next_ripples = []
        for rp in ripples:
            rp["r"] += 280.0 * dt
            rp["alpha"] -= 430.0 * dt
            if rp["alpha"] > 8.0:
                a = int(rp["alpha"])
                cx_r, cy_r, rr = int(rp["x"]), int(rp["y"]), int(rp["r"])
                pygame.draw.circle(fx_layer, (12, 12, 14, a), (cx_r, cy_r), rr, 2)
                pygame.draw.circle(fx_layer, (255, 255, 255, max(0, a - 40)), (cx_r, cy_r), max(1, rr - 2), 1)
                next_ripples.append(rp)
        ripples = next_ripples
        scene_rgba.blit(fx_layer, (0, 0))

        # === 8. MICROSCÓPIO ATÔMICO STM (TECLA Z) ===
        if stm_microscope:
            lens_r = 114
            zoom = 4.2
            lens_x, lens_y = lx_i, ly_i
            lens_surf = pygame.Surface((lens_r * 2 + 4, lens_r * 2 + 4), pygame.SRCALPHA)
            lc = lens_r + 2
            pygame.draw.circle(lens_surf, (12, 13, 16, 244), (lc, lc), lens_r)

            dx_l = ax_2d - lens_x
            dy_l = ay_2d - lens_y
            max_src_r = (lens_r / zoom) + 8.0
            in_lens = np.where((dx_l * dx_l + dy_l * dy_l) <= max_src_r * max_src_r)[0]

            if len(in_lens) > 0:
                sub_order = in_lens[np.argsort(at_3d_cam[in_lens, 2])]
                for k in sub_order:
                    zx = lc + dx_l[k] * zoom
                    zy = lc + dy_l[k] * zoom
                    if (zx - lc) ** 2 + (zy - lc) ** 2 <= (lens_r - 6) ** 2:
                        if prev_at_2d is not None:
                            vx = (ax_2d[k] - prev_at_2d[k, 0]) * zoom * 2.2
                            vy = (ay_2d[k] - prev_at_2d[k, 1]) * zoom * 2.2
                            if abs(vx) + abs(vy) < 42.0:
                                trail_a = int(75 + at_photo_exc[k] * 145)
                                pygame.draw.line(
                                    lens_surf,
                                    (165, 182, 210, trail_a),
                                    (int(zx - vx), int(zy - vy)),
                                    (int(zx), int(zy)),
                                    1,
                                )

                        exc_k = float(at_photo_exc[k])
                        zr = int(np.clip(round(3.0 + at_zf[k] * 12.0 + exc_k * 2.5), 3, 9))
                        if exc_k > 0.12:
                            pygame.draw.circle(
                                lens_surf,
                                (150, 185, 255, int(exc_k * 75)),
                                (int(zx), int(zy)),
                                zr + 3,
                            )

                        bk = int(min(light_levels - 1, max(3, at_bins[k] + 3)))
                        spr = atom_atlas[zr][bk]
                        half = zr + 1
                        lens_surf.blit(spr, (int(zx) - half, int(zy) - half))

            pygame.draw.circle(lens_surf, (235, 235, 240, 235), (lc, lc), lens_r, 2)
            pygame.draw.line(lens_surf, (140, 145, 160, 95), (lc - 14, lc), (lc + 14, lc), 1)
            pygame.draw.line(lens_surf, (140, 145, 160, 95), (lc, lc - 14), (lc, lc + 14), 1)
            pygame.draw.line(lens_surf, (235, 235, 240, 225), (lc - 22, lens_r * 2 - 34), (lc + 22, lens_r * 2 - 34), 2)
            lbl_s = font_tiny.render("STM 10^8x · Ø1.40Å (140pm) · 5Å", True, (230, 235, 245))
            lens_surf.blit(lbl_s, (lc - lbl_s.get_width() // 2, lens_r * 2 - 24))
            scene_rgba.blit(lens_surf, (lens_x - lc, lens_y - lc))

        # Exporta PNG 32-bit com fundo 100% transparente (sem a barra de rodapé)
        if export_png_req:
            pygame.image.save(scene_rgba, "walacejwb_cubo_prototipo.png")
            export_png_req = False
            banner_text = "PNG transparente salvo: walacejwb_cubo_prototipo.png"
            banner_timer = 3.0

        # Rodapé compacto em cápsula escura (legível sobre qualquer papel de parede)
        if banner_timer > 0.0:
            footer = banner_text
        else:
            bg_names = ["Transparente" if win_trans.active else "Transp.(Grade)", "Grade", "Branco"]
            luz_txt = "Auto" if auto_light else "Cursor"
            stm_txt = "ON" if stm_microscope else "OFF"
            footer = (
                f"{PROJECT_NAME} | Luz:{luz_txt} [F] | STM:{stm_txt} [Z] | Fundo:{bg_names[bg_mode]} [B] | "
                f"Dados [D/H] | PNG [P] | JSON [S]"
            )
        f_surf = font_tiny.render(footer, True, (232, 235, 240))
        pill = f_surf.get_rect(center=(WIDTH // 2, HEIGHT - 18)).inflate(18, 8)
        pygame.draw.rect(scene_rgba, (10, 10, 14, 210), pill, border_radius=6)
        scene_rgba.blit(f_surf, f_surf.get_rect(center=pill.center))

        # === 9. APRESENTAÇÃO FINAL NA JANELA ===
        if bg_mode == 0 and win_trans.active:
            present_transparent_window(scene_rgba, screen)
        elif bg_mode in (0, 1):
            screen.blit(checker_bg, (0, 0))
            screen.blit(scene_rgba, (0, 0))
        else:
            screen.blit(studio_bg, (0, 0))
            screen.blit(scene_rgba, (0, 0))

        prev_at_2d = at_2d.copy()
        pygame.display.flip()

if __name__ == "__main__":
    main()
