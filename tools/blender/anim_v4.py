# Caixa do Corre - Motoboy V4: rig extra (bag, olhos) + animacoes a 30 fps.
#
# Uso (Blender 5.x):
#   a) Com o .blend do motoboy aberto (v3 ou v4): rodar este script no Text Editor.
#   b) Linha de comando, partindo do GLB v3 (o .blend v3 nao e necessario):
#      blender -b --factory-startup --python anim_v4.py -- --glb motoboy_app_v3.glb --save Motoboy_Caixa_do_Corre_v4.blend
#   Depois: export_v4.py (decimate + exportar GLB).
#
# Como funciona:
#   - Cada clipe = poses-chave (quadro, pose[, "h"]) em ROTACOES NOS EIXOS DO MUNDO na pose de repouso
#     (X+ = curvar pra frente, Y = inclinar de lado, Z+ = virar pra esquerda do boneco).
#   - Interpolacao por spline (Catmull-Rom/Hermite); "h" = segura (para e sai devagar).
#   - Overlap: cada osso amostra a curva com atraso (cabeca/bracos/maos/dedos atrasam 1-5 quadros,
#     olhos e pupilas ADIANTAM: o olhar chega antes da cabeca).
#   - IK analitico: pes ficam no chao (pernas) e maos vao a pontos (bracos, no espaco do peito ou da cabeca).
#   - Mochila (osso bag): mola simulada a partir do movimento do peito e assada em quadros.
#   - Tudo e assado quadro a quadro (interpolacao linear) nas acoes MB_*.
import bpy, math, os, sys, json
from mathutils import Vector, Quaternion, Matrix

FPS = 30


def _args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    d, i = {}, 0
    while i < len(a):
        if a[i].startswith("--"):
            if i + 1 < len(a) and not a[i + 1].startswith("--"):
                d[a[i][2:]] = a[i + 1]; i += 2
            else:
                d[a[i][2:]] = True; i += 1
        else:
            i += 1
    return d


A = _args()
if A.get("glb"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(A["glb"]))

ARM = bpy.data.objects["Esqueleto_Motoboy"]
for pb in ARM.pose.bones:
    pb.custom_shape = None
ico = bpy.data.objects.get("Icosphere")  # forma de osso criada pelo importador de glTF
if ico and ico.type == "MESH" and not ico.parent and not ico.data.materials:
    bpy.data.objects.remove(ico)
MESHES = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == ARM]


# ===================================================================== 1) RIG EXTRA
def is_outline(o, p):
    m = o.material_slots[p.material_index].material if o.material_slots else None
    return bool(m and m.name == "Contorno")


def side_center(name, sgn):
    o = bpy.data.objects[name]; me = o.data; mw = o.matrix_world
    vs = set()
    for p in me.polygons:
        if not is_outline(o, p):
            vs.update(p.vertices)
    pts = [mw @ me.vertices[i].co for i in vs if (mw @ me.vertices[i].co).x * sgn > 0]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return (lo + hi) / 2


EYE_C = {s: side_center("Cap_olhos", g) for s, g in (("L", 1), ("R", -1))}
PUP_C = {s: side_center("Cap_pupila", g) for s, g in (("L", 1), ("R", -1))}

bpy.context.view_layer.objects.active = ARM
for o in bpy.context.view_layer.objects:
    o.select_set(o == ARM)
bpy.ops.object.mode_set(mode="EDIT")
eb = ARM.data.edit_bones
bag = eb.get("bag") or eb.get("backpack") or eb.new("bag")
bag.name = "bag"
bag.parent = eb["chest"]; bag.use_connect = False
bag.head = (0, 0.17, 1.38); bag.tail = (0, 0.30, 0.95); bag.roll = 0
for s in ("L", "R"):
    e = eb.get("eye." + s) or eb.new("eye." + s)
    e.head = EYE_C[s]; e.tail = EYE_C[s] + Vector((0, -0.04, 0))
    e.parent = eb["head"]; e.use_connect = False; e.align_roll(Vector((0, 0, 1)))
    p = eb.get("pupil." + s) or eb.new("pupil." + s)
    p.head = PUP_C[s]; p.tail = PUP_C[s] + Vector((0, -0.025, 0))
    p.parent = e; p.use_connect = False; p.align_roll(Vector((0, 0, 1)))
for b in eb:
    b.use_deform = True
bpy.ops.object.mode_set(mode="OBJECT")


def vg(o, name):
    return o.vertex_groups.get(name) or o.vertex_groups.new(name=name)


def assign_only(o, idx, gname, w=1.0):
    for g in list(o.data.vertices[idx].groups):
        o.vertex_groups[g.group].remove([idx])
    vg(o, gname).add([idx], w, "REPLACE")


for o in MESHES:
    old = o.vertex_groups.get("backpack")
    if old and not o.vertex_groups.get("bag"):
        old.name = "bag"
for name, bone in (("Cap_olhos", "eye"), ("Cap_olhos_aro", "eye"), ("Cap_iris", "pupil"), ("Cap_pupila", "pupil")):
    o = bpy.data.objects[name]
    for v in o.data.vertices:
        x = (o.matrix_world @ v.co).x
        assign_only(o, v.index, bone + (".L" if x > 0 else ".R"))
for o in MESHES:
    if o.name.startswith(("Mochila_", "Alca_topo")):
        for v in o.data.vertices:
            assign_only(o, v.index, "bag")
    elif o.name.startswith("Alca_mochila"):  # alca: frente no peito, parte de tras acompanha a mochila
        for v in o.data.vertices:
            y = (o.matrix_world @ v.co).y
            w = max(0.0, min(1.0, (y - 0.06) / 0.08)) * 0.8
            for g in list(v.groups):
                o.vertex_groups[g.group].remove([v.index])
            vg(o, "chest").add([v.index], 1 - w, "REPLACE")
            if w > 0:
                vg(o, "bag").add([v.index], w, "REPLACE")
for o in MESHES:  # grupo vazio antigo
    g = o.vertex_groups.get("backpack")
    if g:
        o.vertex_groups.remove(g)

# ===================================================================== 2) BASE DE POSES
BONES = list(ARM.data.bones)
NAMES = [b.name for b in BONES]
PAR = {b.name: (b.parent.name if b.parent else None) for b in BONES}


def depth(n):
    d = 0
    while PAR[n]:
        n = PAR[n]; d += 1
    return d


ORDER = sorted(NAMES, key=lambda n: (depth(n), 0 if n in ("neck", "head") else 1, n))
REST = {b.name: b.matrix_local.copy() for b in BONES}
RINV3 = {n: REST[n].to_3x3().inverted() for n in NAMES}
REL = {n: (REST[PAR[n]].inverted() @ REST[n]) if PAR[n] else REST[n].copy() for n in NAMES}
LEN = {b.name: b.length for b in BONES}
AX = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}
FING = ["index", "middle", "ring", "pinky"]


def k_(s): return 1 if s == "L" else -1


def qrest(n, rots):
    q = Quaternion()
    for ax, d in rots:
        q = Quaternion((RINV3[n] @ AX[ax]).normalized(), math.radians(d)) @ q
    return q


def vrest(n, v): return RINV3[n] @ Vector(v)


def R(x=0, y=0, z=0):
    return [(a, v) for a, v in (("X", x), ("Y", y), ("Z", z)) if v]


def P(*parts):
    """junta poses: 'osso' substitui, '+osso' soma rotacoes, '_param' substitui"""
    out = {}
    for d in parts:
        for k, v in d.items():
            if k.startswith("+"):
                out[k[1:]] = out.get(k[1:], []) + list(v)
            elif k.startswith("_"):
                out[k] = v
            else:
                out[k] = list(v)
    return out


def arm(s, down=72, fwd=4, elbow=14, up=0, twist=0, clav=6, clavf=0):
    """down: 0 = braco aberto (T), 72 = ao lado do corpo, -80 = pra cima; fwd: pra frente;
    elbow: dobra o cotovelo pra frente; up: dobra o antebraco no plano do T (pra cima)"""
    k = k_(s)
    return {"clavicle." + s: [("Y", clav * k), ("Z", -clavf * k)],
            "upper_arm." + s: [("X", twist), ("Y", down * k), ("X", -fwd)],
            "forearm." + s: [("Z", -elbow * k), ("Y", -up * k)]}


def wrist(s, flex=0, side=0, twist=0):
    k = k_(s)
    return {"hand." + s: [("X", twist), ("Y", flex * k), ("Z", side * k)]}


def hand(s, curl=20, spread=0, thumb=10, idx=None, th1=10):
    k = k_(s); d = {}
    for j, f in enumerate(FING):
        c = idx if (f == "index" and idx is not None) else curl
        for i in (1, 2, 3):
            r = [("Y", (c if i == 1 else c * 1.15) * k)]
            if i == 1 and spread:
                r = [("Z", (-1.5 + j) * spread * k)] + r
            d["%s.%02d.%s" % (f, i, s)] = r
    d["thumb.01." + s] = [("Z", th1 * k)]
    d["thumb.02." + s] = [("Y", thumb * k)]
    d["thumb.03." + s] = [("Y", thumb * 1.2 * k)]
    return d


def RELAX(s): return hand(s, 22, 0, 12)
def FIST(s): return hand(s, 78, 0, 32)
def OPEN(s): return hand(s, -6, 7, -4, th1=-14)
def GRIP(s): return hand(s, 58, 0, 28)
def THUMBUP(s): return hand(s, 85, 0, -10, th1=-25)


# olhos: _eye = (largura, altura, sobe/desce m, inclinacao graus: + = canto de dentro sobe)
#        _pup = (dx m pra esquerda do boneco, dz m, escala)
E_NEUT = {"_eye": (1, 1, 0, 0), "_pup": (0, 0, 1)}
E_HAPPY = {"_eye": (1.1, 0.36, 0.009, -6), "_pup": (0, 0.004, 0.8)}
E_SAD = {"_eye": (1.0, 0.58, -0.007, 14), "_pup": (0, -0.006, 1.0)}
E_SCARED = {"_eye": (1.15, 1.22, 0.003, -5), "_pup": (0, 0, 0.5)}
E_CLOSED = {"_eye": (1.06, 0.1, -0.004, 0), "_pup": (0, 0, 0.9)}
E_FOCUS = {"_eye": (1.0, 0.8, -0.002, 0), "_pup": (0, -0.008, 1.0)}

NEUT = P(arm("L"), arm("R"), wrist("L", 4, 4), wrist("R", 4, 4), RELAX("L"), RELAX("R"), E_NEUT,
         {"_loc": (0, 0, -0.012)})

DELAY = {"chest": 1, "neck": 1.5, "head": 2.5, "clavicle": 1, "upper_arm": 1.5, "forearm": 2.5, "hand": 3.5,
         "index": 4, "middle": 4.3, "ring": 4.6, "pinky": 5, "thumb": 4, "eye": -1.5, "pupil": -2.5}


def delay(n): return DELAY.get(n.split(".")[0], 0)


# ===================================================================== 3) MOTOR (amostragem, IK, mola, gravacao)
class Clip:
    def __init__(self, name, length, keys, loop, base=None, ik=1.0, lag=1.0, extra=None, hspace=None, hold=""):
        self.name, self.T, self.loop, self.ik, self.lag, self.extra = name, length, loop, ik, lag, extra
        self.hspace = hspace or {}
        self.hold = hold
        b = NEUT if base is None else P(NEUT, base)
        self.keys = [(k[0], P(b, k[1]), (len(k) > 2 and "h" in k[2])) for k in keys]
        assert self.keys[0][0] == 0


VEC_P = {"_ikL": None, "_ikR": None, "_fL": (0, 0, 0), "_fR": (0, 0, 0), "_tL": 0, "_tR": 0,
         "_ihL": 0, "_ihR": 0, "_hL": None, "_hR": None, "_pL": (0.6, 0.35, -1), "_pR": (-0.6, 0.35, -1)}


def chan(n, pose):
    """pose -> (quat, loc, scale) do osso n"""
    q = qrest(n, pose.get(n, []))
    loc = Vector((0, 0, 0)); scl = Vector((1, 1, 1))
    if n == "root":
        loc = vrest(n, pose.get("_loc", (0, 0, 0)))
        s = pose.get("_sq", 1.0); scl = Vector((1 / math.sqrt(s), s, 1 / math.sqrt(s)))
    elif n.startswith("eye."):
        sx, sz, dz, tilt = pose.get("_eye", (1, 1, 0, 0))
        loc = vrest(n, (0, 0, dz)); scl = Vector((sx, 1, sz))
        q = qrest(n, [("Y", tilt * k_(n[-1]))]) @ q
    elif n.startswith("pupil."):
        dx, dz, s = pose.get("_pup", (0, 0, 1))
        loc = vrest(n, (dx, 0, dz)); scl = Vector((s, 1, s))
    return q, loc, scl


class Track:
    """spline Hermite (Catmull-Rom) sobre vetores; holds = tangente zero"""
    def __init__(self, times, vals, holds, loop, T):
        self.t, self.v, self.h, self.loop, self.T, self.n = times, vals, holds, loop, T, len(times)
        self.m = [self._tan(i) for i in range(self.n)]

    def _get(self, i):
        if self.loop:
            c, r = divmod(i, self.n); return self.t[r] + c * self.T, self.v[r]
        i = max(0, min(self.n - 1, i)); return self.t[i], self.v[i]

    def _tan(self, i):
        if self.h[i] or (not self.loop and (i == 0 or i == self.n - 1)) or self.n < 2:
            return [0.0] * len(self.v[i])
        t0, v0 = self._get(i - 1); t2, v2 = self._get(i + 1)
        return [(b - a) / (t2 - t0) for a, b in zip(v0, v2)]

    def __call__(self, t):
        if self.n == 1:
            return list(self.v[0])
        if self.loop:
            t = t % self.T
        else:
            if t <= self.t[0]: return list(self.v[0])
            if t >= self.t[-1]: return list(self.v[-1])
        i = 0
        while i + 1 < self.n and self.t[i + 1] <= t:
            i += 1
        t0, v0, m0 = self.t[i], self.v[i], self.m[i]
        if i + 1 < self.n:
            t1, v1, m1 = self.t[i + 1], self.v[i + 1], self.m[i + 1]
        else:
            t1, v1, m1 = self.T, self.v[0], self.m[0]
        h = t1 - t0; s = (t - t0) / h
        h00 = 2 * s ** 3 - 3 * s ** 2 + 1; h10 = s ** 3 - 2 * s ** 2 + s; h01 = -2 * s ** 3 + 3 * s ** 2; h11 = s ** 3 - s ** 2
        return [h00 * a + h10 * h * ma + h01 * b + h11 * h * mb for a, b, ma, mb in zip(v0, v1, m0, m1)]


def build_tracks(c):
    times = [k[0] for k in c.keys]; holds = [k[2] for k in c.keys]
    bt = {}
    for n in NAMES:
        vals = []; prev = None
        for _, pose, _h in c.keys:
            q, l, s = chan(n, pose)
            if prev is not None and prev.dot(q) < 0:
                q = -q
            prev = q
            vals.append([q.w, q.x, q.y, q.z, l.x, l.y, l.z, s.x, s.y, s.z])
        bt[n] = Track(times, vals, holds, c.loop, c.T)
    pt = {}
    for p, dflt in VEC_P.items():
        if dflt is None and p.startswith("_ik"):
            dflt = c.ik
        raw = [pose.get(p) for _, pose, _h in c.keys]
        if dflt is not None:  # pesos/offsets: chave que nao diz nada volta ao padrao
            raw = [dflt if r is None else r for r in raw]
        if all(r is None for r in raw):
            if dflt is None:
                continue
            raw = [dflt] * len(raw)
        last = next(r for r in raw if r is not None)
        filled = []
        for r in raw:
            last = r if r is not None else last; filled.append(last)
        vals = [list(v) if isinstance(v, (tuple, list)) else [v] for v in filled]
        pt[p] = Track(times, vals, holds, c.loop, c.T)
    return bt, pt


def basis(q, l, s):
    return Matrix.Translation(l) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((s[0], s[1], s[2], 1))


def two_bone(M0, qa, qb, na, nb, T, pole, w, la=None):
    """IK de 2 ossos: devolve quats (a, b) com a ponta de b em T, cotovelo/joelho do lado de 'pole'"""
    w = max(0.0, min(1.0, w))
    Ma = M0 @ qa.to_matrix().to_4x4()
    S = Ma.translation
    L1 = (Ma.to_3x3() @ Vector((0, LEN[na], 0))).length
    Mb0 = Ma @ REL[nb]
    L2 = ((Mb0 @ qb.to_matrix().to_4x4()).to_3x3() @ Vector((0, LEN[nb], 0))).length
    d = T - S; dist = max(abs(L1 - L2) + 1e-4, min(d.length, (L1 + L2) * 0.9995))
    dv = d.normalized()
    pl = pole - dv * pole.dot(dv)
    pl = pl.normalized() if pl.length > 1e-6 else Vector((0, -1, 0))
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist); h = math.sqrt(max(L1 * L1 - a * a, 0))
    E = S + dv * a + pl * h; Tc = S + dv * dist
    yc = (Ma.to_3x3() @ Vector((0, 1, 0))).normalized()
    Rr = yc.rotation_difference((E - S).normalized())
    qa2 = (M0.to_3x3().inverted() @ (Rr.to_matrix() @ Ma.to_3x3())).to_quaternion().normalized()
    qa2 = qa.slerp(qa2, w) if qa.dot(qa2) >= 0 else qa.slerp(-qa2, w)
    Ma2 = M0 @ qa2.to_matrix().to_4x4()
    M1 = Ma2 @ REL[nb]; Mb = M1 @ qb.to_matrix().to_4x4()
    yc = (Mb.to_3x3() @ Vector((0, 1, 0))).normalized()
    Rr = yc.rotation_difference((Tc - Mb.translation).normalized())
    qb2 = (M1.to_3x3().inverted() @ (Rr.to_matrix() @ Mb.to_3x3())).to_quaternion().normalized()
    qb2 = qb.slerp(qb2, w) if qb.dot(qb2) >= 0 else qb.slerp(-qb2, w)
    return qa2, qb2


def space_mat(M, sp):
    return M[sp] @ REST[sp].inverted()


def eval_clip(c):
    bt, pt = build_tracks(c)
    N = c.T
    frames = []
    for f in range(N + 1):
        ch = {}
        for n in NAMES:
            v = bt[n](f - delay(n) * c.lag)
            ch[n] = [Quaternion(v[:4]).normalized(), Vector(v[4:7]), Vector(v[7:10])]
        prm = {}
        for p, tr in pt.items():
            dl = 2 * c.lag if p[:3] in ("_hL", "_hR", "_pL", "_pR", "_ih") else 0
            v = tr(f - dl); prm[p] = v[0] if len(v) == 1 else Vector(v)
        if c.extra:
            ex = c.extra(f)
            for n, rots in ex.items():
                if n == "_loc":
                    ch["root"][1] = ch["root"][1] + vrest("root", rots)
                elif n == "_blink":
                    for s in ("L", "R"):
                        ch["eye." + s][2] = Vector((ch["eye." + s][2].x, 1, ch["eye." + s][2].z * rots))
                elif not n.startswith("_"):
                    ch[n][0] = qrest(n, rots) @ ch[n][0]
        M = {}
        for n in ORDER:
            par = PAR[n]
            base = (M[par] @ REL[n]) if par else REL[n].copy()
            s = n[-1]
            if n.startswith("upper_arm.") and prm.get("_ih" + s, 0) > 1e-3 and ("_h" + s) in prm:
                sp = c.hspace.get(s, "chest")
                Tw = space_mat(M, sp) @ prm["_h" + s]
                pole = space_mat(M, "chest").to_3x3() @ prm["_p" + s]
                M0 = base @ Matrix.Translation(ch[n][1])
                qa, qb = two_bone(M0, ch[n][0], ch["forearm." + s][0], n, "forearm." + s, Tw, pole, prm["_ih" + s])
                ch[n][0] = qa; ch["forearm." + s][0] = qb
            if n.startswith("thigh.") and prm.get("_ik" + s, 0) > 1e-3:
                foot, toe = "foot." + s, "toe." + s
                pitch = math.radians(prm.get("_t" + s, 0))
                Rp = Quaternion((1, 0, 0), pitch)
                A0 = REST[foot].translation; B0 = REST[toe].translation
                Tw = B0 + Rp @ (A0 - B0) + prm.get("_f" + s, Vector())
                pole = Vector((0.15 * k_(s), -1, 0))
                w = max(0.0, min(1.0, prm["_ik" + s]))
                qa, qb = two_bone(base, ch[n][0], ch["shin." + s][0], n, "shin." + s, Tw, pole, w)
                ch[n][0] = qa; ch["shin." + s][0] = qb
                Mt = base @ qa.to_matrix().to_4x4(); Ms = Mt @ REL["shin." + s] @ qb.to_matrix().to_4x4()
                M1 = Ms @ REL[foot]
                tgt = Rp.to_matrix() @ REST[foot].to_3x3()
                qf = (M1.to_3x3().inverted() @ tgt).to_quaternion().normalized()
                q0 = ch[foot][0]
                ch[foot][0] = q0.slerp(qf if q0.dot(qf) >= 0 else -qf, w)
                ch[toe][0] = qrest(toe, [("X", -math.degrees(pitch) * w)]) @ ch[toe][0]
            M[n] = base @ basis(*ch[n])
        frames.append((ch, M))
    bag_spring(c, frames)
    return frames


def bag_spring(c, frames):
    N = c.T
    W = [M["chest"] @ REL["bag"] for ch, M in frames]
    p = [w.translation.copy() for w in W]
    y = [(w.to_3x3() @ Vector((0, 1, 0))).normalized() for w in W]
    K = (2 * math.pi * 2.6) ** 2; C = 2 * 0.22 * math.sqrt(K); Lp = 0.3; sub = 8; dt = 1.0 / FPS / sub
    n = N if c.loop else N + 1
    def P_(i):
        if c.loop: return p[i % N]
        return p[max(0, min(N, i))]
    u = y[0].copy(); w = Vector()
    out = []
    for cyc in range(3 if c.loop else 1):
        out = []
        for f in range(n):
            a = (P_(f + 1) - 2 * P_(f) + P_(f - 1)) * FPS * FPS
            for _ in range(sub):
                acc = K * (y[f] - u) - C * w - a / Lp * 0.6
                acc -= u * acc.dot(u)
                w += acc * dt; w -= u * w.dot(u)
                u = (u + w * dt).normalized()
            out.append(u.copy())
    if c.loop:
        out.append(out[0])
    for f, (ch, M) in enumerate(frames):
        uu = out[f]
        ang = y[f].angle(uu, 0.0)
        mx = math.radians(20)
        if ang > mx:
            uu = y[f].slerp(uu, mx / ang)
        Rr = y[f].rotation_difference(uu)
        W3 = W[f].to_3x3()
        q = (W3.inverted() @ Rr.to_matrix() @ W3).to_quaternion().normalized()
        ch["bag"][0] = q @ ch["bag"][0]


LOCSCL = lambda n: n == "root" or n.startswith(("eye.", "pupil."))
INFO = {}
EPS = 0.0015  # ~0,17 grau no quaternion / 1,5 mm / 0,15% de escala


def thin(series, nf):
    """quadros que a interpolacao linear entre vizinhos ja reproduz sao descartados (mesmos quadros pra todos os canais)"""
    def ok(a, b):
        for vals in series:
            for f in range(a + 1, b):
                t = (f - a) / (b - a)
                for i in range(len(vals[0])):
                    if abs(vals[a][i] + (vals[b][i] - vals[a][i]) * t - vals[f][i]) > EPS:
                        return False
        return True
    keep = [0]; a = 0
    for f in range(1, nf):
        if f == nf - 1 or not ok(a, f + 1):
            keep.append(f); a = f
    return keep


def write(c, frames):
    name = "MB_" + c.name
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name); act.use_fake_user = True
    ARM.animation_data_create(); ARM.animation_data.action = act
    nf = len(frames)
    for n in NAMES:
        pb = ARM.pose.bones[n]; pb.rotation_mode = "QUATERNION"
        qs = []; prev = None
        for ch, M in frames:
            q = ch[n][0]
            if prev is not None and prev.dot(q) < 0:
                q = -q
            prev = q; qs.append(q)
        series = [("rotation_quaternion", [[q.w, q.x, q.y, q.z] for q in qs])]
        if LOCSCL(n):
            series.append(("location", [list(ch[n][1]) for ch, M in frames]))
            series.append(("scale", [list(ch[n][2]) for ch, M in frames]))
        keep = thin([vals for _, vals in series], nf)
        for prop, vals in series:
            path = 'pose.bones["%s"].%s' % (n, prop)
            for i in range(len(vals[0])):
                fc = act.fcurve_ensure_for_datablock(ARM, path, index=i, group_name=n)
                fc.keyframe_points.clear()
                fc.keyframe_points.add(len(keep))
                co = []
                for f in keep:
                    co += [float(f), float(vals[f][i])]
                fc.keyframe_points.foreach_set("co", co)
                fc.keyframe_points.foreach_set("interpolation", [1] * len(keep))  # LINEAR
                fc.update()
    act.use_frame_range = True; act.frame_start = 0; act.frame_end = c.T
    act.use_cyclic = c.loop
    INFO[name] = {"loop": c.loop, "frames": c.T, "seconds": round(c.T / FPS, 3), "hold": c.hold}


# ===================================================================== 4) CLIPES
import random


def blink(f, at):
    m = 1.0
    for a in at:
        r = f - a
        if 0 <= r < 2: m = min(m, 1 - 0.45 * r)
        elif 2 <= r < 3: m = min(m, 0.1)
        elif 3 <= r < 7: m = min(m, 0.1 + 0.9 * (r - 3) / 4)
    return m


def wave_(f, per, ph=0.0): return math.sin(2 * math.pi * f / per + ph)


CLIPS = []
L, Rt = "L", "R"

# ---------------------------------------------------------------- PARADO (loop 4 s): respira, troca o peso, olha em volta
def shift(s):
    return {"_loc": (0.02 * s, 0, -0.014), "hips": R(y=-4 * s), "spine": R(y=3 * s), "chest": R(y=1.5 * s), "head": R(y=-1 * s)}
def ex_parado(f):
    b = wave_(f, 60)
    return {"chest": R(x=-1.6 * b), "clavicle.L": R(y=-1.4 * b), "clavicle.R": R(y=1.4 * b), "neck": R(x=0.8 * b),
            "_blink": blink(f, [14, 70, 76])}
CLIPS.append(Clip("Parado", 120, [
    (0, P(shift(1), {"head": R(x=2)})),
    (22, P(shift(1), {"head": R(x=-2, z=16), "neck": R(z=6), "chest": R(z=3), "_pup": (0.013, 0.002, 1)})),
    (40, P(shift(0.6), {"head": R(x=0, z=18), "neck": R(z=6), "chest": R(z=3), "_pup": (0.012, 0, 1)}), "h"),
    (60, P(shift(-1), {"head": R(x=6, z=-5), "_pup": (-0.005, -0.005, 1)})),
    (84, P(shift(-1), {"head": R(x=-4, z=-13), "neck": R(z=-4), "_pup": (-0.012, 0.004, 1)}), "h"),
    (102, P(shift(0.2), {"head": R(x=2, z=0), "_pup": (0, 0, 1)})),
], True, extra=ex_parado, hold="nada"))

# ---------------------------------------------------------------- FELIZ (loop): passinho de lado, punhos bombando
def beat(s):
    a, b = ("L", "R") if s > 0 else ("R", "L")
    return P(arm(a, down=58, fwd=38, elbow=105, clav=-4), arm(b, down=62, fwd=12, elbow=78), FIST("L"), FIST("R"),
             wrist("L", 12), wrist("R", 12), E_HAPPY,
             {"_loc": (0.05 * s, 0, -0.05), "_sq": 0.95, "hips": R(y=-6 * s, z=6 * s), "spine": R(x=2, y=4 * s),
              "chest": R(x=4, y=3 * s, z=8 * s), "neck": R(y=-3 * s), "head": R(x=5, y=-7 * s),
              "_t" + b: 30, "_f" + b: (-0.02 * s, -0.01, 0), "_t" + a: 0, "_f" + a: (0, 0, 0)})
def up_(s):
    return P(arm("L", down=60, fwd=24, elbow=92), arm("R", down=60, fwd=24, elbow=92), FIST("L"), FIST("R"),
             wrist("L", 6), wrist("R", 6), E_HAPPY,
             {"_loc": (0.012 * s, 0, 0.0), "_sq": 1.035, "hips": R(z=0), "chest": R(x=-3), "head": R(x=-6, y=2 * s),
              "_tL": 8, "_tR": 8, "_fL": (0, 0, 0), "_fR": (0, 0, 0)})
CLIPS.append(Clip("Feliz", 40, [(0, beat(1)), (10, up_(1)), (20, beat(-1)), (30, up_(-1))], True,
                  extra=lambda f: {"_blink": 1.0}, hold="nada (punhos fechados)"))

# ---------------------------------------------------------------- TRISTE (loop 3,2 s): cabisbaixo, chuta uma pedrinha, suspira
SAD = P(arm("L", down=80, fwd=2, elbow=8, clav=14), arm("R", down=80, fwd=2, elbow=8, clav=14), hand("L", 14, 0, 6), hand("R", 14, 0, 6),
        E_SAD, {"spine": R(x=8), "chest": R(x=10), "neck": R(x=10), "head": R(x=16), "_loc": (0.012, 0, -0.03)})
CLIPS.append(Clip("Triste", 96, [
    (0, {"head": R(x=16, z=4)}),
    (16, {"head": R(x=24, z=-10), "_pup": (-0.006, -0.008, 1)}, "h"),
    (30, {"_ikR": 0, "thigh.R": R(x=16), "shin.R": R(x=42), "foot.R": R(x=12), "_loc": (0.03, 0, -0.035),
          "hips": R(y=-5), "spine": R(x=9, y=4), "head": R(x=24, z=-10), "_pup": (-0.006, -0.009, 1),
          **arm("R", down=80, fwd=12, elbow=10, clav=14), **arm("L", down=80, fwd=-6, elbow=8, clav=14)}),
    (38, {"_ikR": 0, "thigh.R": R(x=-30), "shin.R": R(x=10), "foot.R": R(x=-26), "_loc": (0.034, 0, -0.025),
          "hips": R(y=-5, z=-4), "spine": R(x=5, y=3, z=6), "head": R(x=18, z=-6), "_pup": (-0.004, -0.004, 1),
          **arm("R", down=80, fwd=-12, elbow=10, clav=14), **arm("L", down=80, fwd=14, elbow=10, clav=14)}),
    (43, {"_ikR": 0, "thigh.R": R(x=-36), "shin.R": R(x=4), "foot.R": R(x=-30), "_loc": (0.032, 0, -0.022),
          "spine": R(x=5, y=3, z=7), "head": R(x=14, z=-4), "_pup": (-0.004, 0.0, 1)}),
    (54, {"_ikR": 1, "_tR": 10, "_loc": (0.02, 0, -0.03), "head": R(x=14, z=-3), "_pup": (-0.003, -0.002, 1)}),
    (64, {"chest": R(x=3), "head": R(x=8), "clavicle.L": R(y=-4), "clavicle.R": R(y=4), "_sq": 1.012,
          "_eye": (1.0, 0.72, -0.004, 12), "_loc": (0.012, 0, -0.02)}),
    (78, {"chest": R(x=14), "head": R(x=21, z=3), "_sq": 0.985, "_loc": (0.012, 0, -0.035),
          "_eye": (1.0, 0.5, -0.008, 15)}, "h"),
], True, base=SAD, extra=lambda f: {"_blink": blink(f, [6, 86])}, hold="nada"))

# ---------------------------------------------------------------- ASSUSTADO (loop 2 s): encolhido, treme, olha pros lados
SC = P(arm("L", down=50, fwd=42, elbow=125, clav=-14, clavf=8), arm("R", down=50, fwd=42, elbow=125, clav=-14, clavf=8),
       wrist("L", -22), wrist("R", -22), OPEN("L"), OPEN("R"), E_SCARED,
       {"spine": R(x=-4), "chest": R(x=-6), "neck": R(x=10), "head": R(x=-12), "_loc": (0, 0.02, -0.075), "_sq": 0.97,
        "_fL": (0.03, 0, 0), "_fR": (-0.03, 0, 0)})
def ex_scared(f):
    return {"head": R(x=1.6 * wave_(f, 4)), "chest": R(y=1.2 * wave_(f, 6, 1)), "spine": R(z=0.8 * wave_(f, 5, 2)),
            "upper_arm.L": R(x=2.2 * wave_(f, 4, .5)), "upper_arm.R": R(x=2.2 * wave_(f, 4, 2)),
            "hand.L": R(z=3 * wave_(f, 3)), "hand.R": R(z=-3 * wave_(f, 3, 1)),
            "_loc": (0.003 * wave_(f, 4), 0, 0.002 * wave_(f, 3)), "_blink": blink(f, [31])}
CLIPS.append(Clip("Assustado", 60, [
    (0, {}),
    (5, {"head": R(x=-12, z=32), "neck": R(x=10, z=8), "chest": R(x=-6, z=6), "_pup": (0.017, 0, 0.5), "_loc": (-0.016, 0.02, -0.075)}),
    (18, {"head": R(x=-10, z=35), "neck": R(x=10, z=8), "chest": R(x=-6, z=7), "_pup": (0.017, 0.002, 0.5), "_loc": (-0.018, 0.02, -0.075)}, "h"),
    (23, {"head": R(x=-12, z=-33), "neck": R(x=10, z=-8), "chest": R(x=-6, z=-6), "_pup": (-0.017, 0, 0.5), "_loc": (0.016, 0.02, -0.075)}),
    (37, {"head": R(x=-10, z=-35), "neck": R(x=10, z=-8), "chest": R(x=-6, z=-7), "_pup": (-0.017, 0.002, 0.5), "_loc": (0.018, 0.02, -0.075)}, "h"),
    (44, {"head": R(x=-24), "neck": R(x=4), "_pup": (0, 0.012, 0.5), "_loc": (0, 0.03, -0.08)}),
    (52, {}, "h"),
], True, base=SC, lag=0.6, extra=ex_scared, hold="nada (maos abertas)"))

# ---------------------------------------------------------------- TCHAU (ociosa, 2,2 s)
def wv(up, side, down=2):
    return P(arm("R", down=down, fwd=28, elbow=0, up=up, clav=-12), wrist("R", 0, side, -20), OPEN("R"), E_HAPPY,
             {"spine": R(y=-5), "chest": R(y=-4, z=-5), "head": R(x=-3, y=-10), "_loc": (0.012, 0, -0.012)})
CLIPS.append(Clip("Tchau", 66, [
    (0, {}),
    (6, {**arm("R", down=78, fwd=-10, elbow=24), "_loc": (-0.01, 0, -0.032), "spine": R(y=3), "head": R(y=4, x=4),
         "_eye": (1.05, 0.7, 0.004, -3)}),
    (14, wv(100, 0, down=-8)),
    (18, wv(82, 10)),
    (23, wv(68, 30)), (29, wv(100, -24)), (35, wv(68, 30)), (41, wv(100, -24)), (47, wv(74, 20)),
    (54, {**arm("R", down=40, fwd=16, elbow=20, up=30), **OPEN("R"), "_loc": (0, 0, -0.016)}),
    (61, {"_loc": (0, 0, -0.018)}),
    (66, {}, "h"),
], False, hold="nada (mao direita aberta acenando)"))

# ---------------------------------------------------------------- ALONGAR (ociosa, 3,3 s)
UP = P(arm("L", down=-52, fwd=10, elbow=0, up=22, clav=-18), arm("R", down=-52, fwd=10, elbow=0, up=22, clav=-18),
       wrist("L", -30), wrist("R", -30), OPEN("L"), OPEN("R"), E_CLOSED,
       {"_loc": (0, 0, 0.0), "_sq": 1.055, "_tL": 18, "_tR": 18, "chest": R(x=-10), "spine": R(x=-4), "neck": R(x=-6), "head": R(x=-14)})
def ex_alongar(f):
    d = {}
    if 78 <= f <= 94:
        a = (94 - f) / 16.0
        d = {"upper_arm.L": R(x=7 * a * wave_(f, 4)), "upper_arm.R": R(x=7 * a * wave_(f, 4, 1.6)),
             "hand.L": R(y=14 * a * wave_(f, 4, .8)), "hand.R": R(y=-14 * a * wave_(f, 4, 2.4)),
             "chest": R(z=3 * a * wave_(f, 8))}
    d["_blink"] = blink(f, [96])
    return d
CLIPS.append(Clip("Alongar", 100, [
    (0, {}),
    (8, {**arm("L", down=80, fwd=16, elbow=30), **arm("R", down=80, fwd=16, elbow=30), "_loc": (0, 0, -0.055),
         "spine": R(x=10), "head": R(x=10), "_eye": (1.04, 0.6, -0.003, 0)}),
    (22, UP),
    (32, P(UP, {"_sq": 1.065, "chest": R(x=-12), "head": R(x=-16)}), "h"),
    (44, P(UP, {"_sq": 1.03, "_tL": 0, "_tR": 0, "_loc": (-0.02, 0, -0.012), "spine": R(x=-2, y=12), "chest": R(x=-4, y=9), "head": R(x=-6, y=6)})),
    (58, P(UP, {"_sq": 1.03, "_tL": 0, "_tR": 0, "_loc": (0.02, 0, -0.012), "spine": R(x=-2, y=-12), "chest": R(x=-4, y=-9), "head": R(x=-6, y=-6)}), "h"),
    (70, {**arm("L", down=8, fwd=0, elbow=0, up=12, clav=-6), **arm("R", down=8, fwd=0, elbow=0, up=12, clav=-6),
          **OPEN("L"), **OPEN("R"), "chest": R(x=-6), "head": R(x=-4), "_eye": (1.05, 0.85, 0.002, 0), "_sq": 1.02}),
    (78, {**arm("L", down=86, fwd=-8, elbow=4), **arm("R", down=86, fwd=-8, elbow=4), "_loc": (0, 0, -0.03),
          "chest": R(x=4), "head": R(x=6), **E_HAPPY}),
    (92, {**E_HAPPY}),
    (100, {}, "h"),
], False, extra=ex_alongar, hold="nada"))

# ---------------------------------------------------------------- CELULAR (ociosa, 3,6 s): olha o celular, ri, guarda
PH = P(arm("R", down=66, fwd=46, elbow=104, clav=4), wrist("R", -6, 0, -40), GRIP("R"), E_FOCUS,
       {"_ihR": 1, "_hR": (-0.07, -0.27, 1.13), "_pR": (-0.8, 0.4, -1),
        "head": R(x=22, z=-8), "neck": R(x=8), "chest": R(x=3, z=-3), "_pup": (-0.004, -0.011, 1)})
def ex_cel(f):
    d = {"_blink": blink(f, [44, 92])}
    for a in (30, 35, 41, 47, 76, 81):
        r = f - a
        if 0 <= r < 5:
            v = math.sin(math.pi * r / 5)
            d["thumb.02.R"] = R(y=-18 * v); d["thumb.03.R"] = R(y=-14 * v)
    if 56 <= f <= 70:
        d["chest"] = R(x=-3 * abs(wave_(f, 10))); d["clavicle.L"] = R(y=-3 * abs(wave_(f, 10))); d["clavicle.R"] = R(y=3 * abs(wave_(f, 10)))
    return d
CLIPS.append(Clip("Celular", 108, [
    (0, {}),
    (10, {**arm("R", down=80, fwd=-6, elbow=32), **wrist("R", 12), **GRIP("R"), "head": R(x=10, z=-10), "_pup": (-0.006, -0.006, 1)}),
    (20, P(PH, {"_hR": (-0.07, -0.28, 1.16)})),
    (26, PH, "h"),
    (54, PH),
    (58, P(PH, {"head": R(x=12, z=-6), "chest": R(x=-2), **E_HAPPY})),
    (68, P(PH, {"head": R(x=14, z=-6), **E_HAPPY}), "h"),
    (74, PH), (84, PH, "h"),
    (94, {**arm("R", down=80, fwd=-4, elbow=34), **wrist("R", 12), **GRIP("R"), "head": R(x=6, z=-4)}),
    (102, {}), (108, {}, "h"),
], False, extra=ex_cel, hold="mao direita (hand.R): celular, quadros 14-96"))

# ---------------------------------------------------------------- AJEITAR CAPACETE (ociosa, 2,8 s)
HH = P(arm("L", down=-20, fwd=20, elbow=10, up=95, clav=-10), arm("R", down=-20, fwd=20, elbow=10, up=95, clav=-10),
       wrist("L", 0, -10, 70), wrist("R", 0, -10, 70), hand("L", 12, 3, 0), hand("R", 12, 3, 0),
       {"_ihL": 1, "_ihR": 1, "_hL": (0.25, -0.01, 1.53), "_hR": (-0.25, -0.01, 1.53),
        "_pL": (1, 0.3, -0.3), "_pR": (-1, 0.3, -0.3), "_eye": (1.0, 0.85, 0, 0)})
CLIPS.append(Clip("AjeitarCapacete", 84, [
    (0, {}),
    (8, {**arm("L", down=82, fwd=-6), **arm("R", down=82, fwd=-6), "_loc": (0, 0, -0.03), "head": R(x=4)}),
    (17, P(HH, {"_hL": (0.26, -0.01, 1.56), "_hR": (-0.26, -0.01, 1.56)})),
    (21, HH, "h"),
    (27, P(HH, {"head": R(z=10), "neck": R(z=3)})),
    (33, P(HH, {"head": R(z=-10), "neck": R(z=-3)})),
    (39, P(HH, {"head": R(x=7), "_sq": 0.975, "_loc": (0, 0, -0.03), "_eye": (1.04, 0.4, 0, 0)}), "h"),
    (46, P(HH, {"_ihL": 0.4, "_ihR": 0.4, "head": R(x=-2)})),
    (54, {**arm("R", down=62, fwd=42, elbow=96, clav=-2), **wrist("R", 0, 0, 60), **THUMBUP("R"), "head": R(x=10, y=-6), **E_HAPPY}),
    (58, {**arm("R", down=60, fwd=44, elbow=100, clav=-4), **wrist("R", 0, 0, 60), **THUMBUP("R"), "head": R(x=-4, y=-8), **E_HAPPY}),
    (70, {**arm("R", down=60, fwd=44, elbow=100, clav=-4), **wrist("R", 0, 0, 60), **THUMBUP("R"), "head": R(x=0, y=-6), **E_HAPPY}, "h"),
    (78, {"_loc": (0, 0, -0.016)}),
    (84, {}, "h"),
], False, hspace={"L": "head", "R": "head"}, hold="nada (maos no capacete; joinha com a direita)"))

# ---------------------------------------------------------------- PULO (evento, 1,6 s): agacha, salta com soco no ar, aterrissa amassando
CROUCH = {"_loc": (0, 0.02, -0.14), "_sq": 0.93, "spine": R(x=16), "chest": R(x=6), "head": R(x=-8),
          **arm("L", down=74, fwd=-28, elbow=22), **arm("R", down=74, fwd=-28, elbow=22), **FIST("L"), **FIST("R"),
          "_eye": (1.05, 0.75, 0.003, -4)}
CLIPS.append(Clip("Pulo", 50, [
    (0, {}),
    (7, CROUCH, "h"),
    (11, {"_ikL": 0, "_ikR": 0, "_loc": (0, 0, 0.17), "_sq": 1.09, "spine": R(x=-6), "chest": R(x=-6), "head": R(x=-16),
          "thigh.L": R(x=6), "shin.L": R(x=6), "foot.L": R(x=32), "thigh.R": R(x=8), "shin.R": R(x=6), "foot.R": R(x=32),
          **arm("R", down=-55, fwd=32, elbow=0, clav=-16), **arm("L", down=70, fwd=-22, elbow=40), **FIST("L"), **FIST("R"), **E_HAPPY}),
    (17, {"_ikL": 0, "_ikR": 0, "_loc": (0, 0, 0.34), "_sq": 1.0, "spine": R(x=-4), "chest": R(x=-4, z=-6), "head": R(x=-14, y=-4),
          "thigh.L": R(x=-46), "shin.L": R(x=72), "foot.L": R(x=8), "thigh.R": R(x=-20), "shin.R": R(x=38), "foot.R": R(x=14),
          **arm("R", down=-62, fwd=24, elbow=4, clav=-18), **arm("L", down=60, fwd=10, elbow=90), **FIST("L"), **FIST("R"), **E_HAPPY}, "h"),
    (23, {"_ikL": 0, "_ikR": 0, "_loc": (0, 0, 0.18), "_sq": 1.03, "spine": R(x=2), "head": R(x=-8),
          "thigh.L": R(x=-16), "shin.L": R(x=22), "foot.L": R(x=10), "thigh.R": R(x=-14), "shin.R": R(x=18), "foot.R": R(x=10),
          **arm("R", down=-40, fwd=24, elbow=20, clav=-10), **arm("L", down=40, fwd=8, elbow=40), **FIST("L"), **FIST("R"), **E_HAPPY}),
    (26, {"_ikL": 1, "_ikR": 1, "_loc": (0, 0, -0.01), "_sq": 1.0, "spine": R(x=6),
          **arm("R", down=10, fwd=16, elbow=30), **arm("L", down=40, fwd=8, elbow=30), **OPEN("L"), **OPEN("R"), **E_HAPPY}),
    (29, {"_loc": (0, 0.01, -0.13), "_sq": 0.9, "spine": R(x=16), "chest": R(x=8), "head": R(x=4),
          **arm("R", down=40, fwd=20, elbow=40), **arm("L", down=40, fwd=20, elbow=40), **OPEN("L"), **OPEN("R"), **E_HAPPY}),
    (37, {"_loc": (0, 0, 0.004), "_sq": 1.025, "spine": R(x=-3), "head": R(x=-4), **E_HAPPY}),
    (43, {"_loc": (0, 0, -0.016), **E_HAPPY}),
    (50, {}, "h"),
], False, hold="nada (punho direito fechado no soco)"))

# ---------------------------------------------------------------- DINHEIRO (evento, 3,2 s): conta notas e comemora
MO = P(arm("L", down=66, fwd=42, elbow=96), arm("R", down=66, fwd=40, elbow=100), wrist("L", -10, 0, -70), wrist("R", 0, 0, -50),
       GRIP("L"), hand("R", 30, 0, 0), E_FOCUS,
       {"_ihL": 1, "_ihR": 1, "_hL": (0.05, -0.27, 1.11), "_hR": (-0.04, -0.29, 1.15),
        "head": R(x=20, z=2), "neck": R(x=6), "_pup": (0.002, -0.011, 1)})
def flick(i):
    return P(MO, {"_hR": (-0.02 + 0.015 * (i % 2), -0.3, 1.17), **wrist("R", 10, 18, -50),
                  "head": R(x=24, z=2 + (2 if i % 2 else -2)), "_eye": (1.04, 0.62, 0.004, -3)})
CLIPS.append(Clip("Dinheiro", 96, [
    (0, {}),
    (12, P(MO, {"_hL": (0.06, -0.26, 1.13)})),
    (18, MO, "h"),
    (24, flick(0)), (30, MO), (35, flick(1)), (41, MO), (46, flick(2)), (52, MO), (57, flick(3)), (63, MO, "h"),
    (68, P(MO, {"_ihR": 0, **arm("R", down=70, fwd=-8, elbow=60), **FIST("R"), "_loc": (0, 0, -0.04), "_sq": 0.96, **E_HAPPY})),
    (74, P(MO, {"_ihR": 0, **arm("R", down=-20, fwd=30, elbow=0, up=70, clav=-14), **FIST("R"), "_loc": (0, 0, 0.0), "_sq": 1.04,
                "head": R(x=-8, y=-6), "_tL": 14, "_tR": 14, **E_HAPPY})),
    (80, P(MO, {"_ihR": 0, **arm("R", down=-10, fwd=30, elbow=0, up=85, clav=-12), **FIST("R"), "head": R(x=-4, y=-6), **E_HAPPY}), "h"),
    (88, {"_loc": (0, 0, -0.018), **E_HAPPY}),
    (96, {}, "h"),
], False, hold="mao esquerda (hand.L): maco de notas; direita conta e comemora"))

# ---------------------------------------------------------------- COMENDO (evento, 3,2 s)
MOUTH = P(arm("R", down=56, fwd=52, elbow=124, clav=-4), wrist("R", -16, 0, -60), GRIP("R"),
          {"_ihR": 1, "_hR": (-0.1, -0.29, 1.36), "_pR": (-1, 0.2, -0.6), "head": R(x=6), "neck": R(x=4)})
def chew(i):
    return {"head": R(x=6 + (4 if i % 2 else -2), z=(2 if i % 2 else -2)), "_sq": 1 - (0.01 if i % 2 else 0), **E_HAPPY}
PAT = lambda a: P(arm("L", down=74, fwd=24, elbow=70 + a), wrist("L", 10), OPEN("L"))
CLIPS.append(Clip("Comendo", 96, [
    (0, {}),
    (8, {**arm("R", down=76, fwd=10, elbow=40), **GRIP("R"), "spine": R(x=-3), "head": R(x=-4), "_eye": (1.08, 1.1, 0.002, 0)}),
    (18, P(MOUTH, {"_hR": (-0.1, -0.3, 1.33), "head": R(x=-2), "_eye": (1.08, 1.1, 0.002, 0)})),
    (23, P(MOUTH, {"head": R(x=14), "neck": R(x=6), "_eye": (1.05, 0.25, 0, 0)})),
    (28, P(MOUTH, {"_ihR": 0.6, **arm("R", down=66, fwd=40, elbow=96), "head": R(x=2), **E_HAPPY})),
    (34, P({"_ihR": 0, **arm("R", down=70, fwd=34, elbow=90), **GRIP("R"), **wrist("R", -10, 0, -60)}, chew(0), PAT(0))),
    (40, P({"_ihR": 0, **arm("R", down=70, fwd=34, elbow=90), **GRIP("R"), **wrist("R", -10, 0, -60)}, chew(1), PAT(10))),
    (46, P({"_ihR": 0, **arm("R", down=70, fwd=34, elbow=90), **GRIP("R"), **wrist("R", -10, 0, -60)}, chew(2), PAT(0))),
    (52, P({"_ihR": 0, **arm("R", down=70, fwd=34, elbow=90), **GRIP("R"), **wrist("R", -10, 0, -60)}, chew(3), PAT(10))),
    (60, P(MOUTH, {"_hR": (-0.1, -0.3, 1.33), **E_HAPPY})),
    (64, P(MOUTH, {"head": R(x=14), "neck": R(x=6), "_eye": (1.05, 0.25, 0, 0)})),
    (70, P({"_ihR": 0, **arm("R", down=70, fwd=34, elbow=90), **GRIP("R"), **wrist("R", -10, 0, -60)}, chew(1))),
    (76, P({"_ihR": 0, **arm("R", down=72, fwd=30, elbow=80), **GRIP("R")}, chew(2))),
    (86, {**arm("R", down=76, fwd=8, elbow=30), **GRIP("R"), **E_HAPPY, "_loc": (0, 0, -0.018)}),
    (96, {}, "h"),
], False, hold="mao direita (hand.R): lanche; esquerda bate na barriga"))

# ---------------------------------------------------------------- GASOLINA (evento, 2,8 s): galao pesado na esquerda
HEAVY = P(arm("L", down=86, fwd=0, elbow=4, clav=20), arm("R", down=56, fwd=10, elbow=34, clav=-4), GRIP("L"), hand("R", 10, 4, 0),
          {"_loc": (-0.035, 0, -0.04), "hips": R(y=6), "spine": R(x=4, y=-9), "chest": R(y=-7), "head": R(y=5),
           "_eye": (1.0, 0.75, -0.002, 6)})
CLIPS.append(Clip("Gasolina", 84, [
    (0, {}),
    (8, {**arm("L", down=82, fwd=10, elbow=30), **GRIP("L"), "_loc": (0.01, 0, -0.07), "spine": R(x=12), "head": R(x=8, z=8),
         "_eye": (1.0, 0.8, 0, 0)}),
    (16, P(HEAVY, {"_loc": (-0.04, 0, -0.07), "_sq": 0.96}), "h"),
    (24, P(HEAVY, {"_loc": (-0.03, 0, -0.03), "_sq": 1.01})),
    (32, P(HEAVY, {"_loc": (-0.036, 0, -0.05)})),
    (44, P(HEAVY, {"head": R(x=20, y=5, z=-6), "neck": R(x=8), "chest": R(x=8, y=-7), **E_SAD, "_sq": 0.975,
                   "_loc": (-0.036, 0, -0.055)}), "h"),
    (58, P(HEAVY, {"head": R(x=6, y=5), "chest": R(x=-2, y=-7), "_eye": (1, 0.7, -0.004, 10), "_sq": 1.01})),
    (72, P(HEAVY, {"_eye": (1, 0.8, -0.002, 6)})),
    (84, P(HEAVY, {"_eye": (1, 0.85, 0, 4)}), "h"),
], False, hold="mao esquerda (hand.L): galao (o clipe termina ainda segurando)"))

# ---------------------------------------------------------------- MANUTENCAO (evento, 2,8 s): aperta com a chave, limpa a testa
TOOL = P(arm("R", down=62, fwd=50, elbow=40), arm("L", down=72, fwd=24, elbow=50), FIST("R"), GRIP("L"), E_FOCUS,
         {"_ihR": 1, "_hR": (-0.17, -0.3, 1.04), "_pR": (-1, 0.3, -0.5),
          "_loc": (0, -0.01, -0.07), "spine": R(x=16), "chest": R(x=6), "head": R(x=14, z=-10), "_pup": (-0.004, -0.008, 1)})
def turn(i):
    s = 1 if i % 2 == 0 else -1
    return P(TOOL, {**wrist("R", 10 * s, 0, -30 * s), "chest": R(x=6, z=4 * s), "_sq": 0.98 if s > 0 else 0.995,
                    "_eye": (1.04, 0.55 if s > 0 else 0.8, 0, 0)})
WIPE = lambda sd: P(arm("L", down=20, fwd=60, elbow=118, clav=-12), wrist("L", 0, 20 * sd, 80), OPEN("L"),
                    {"_ihL": 1, "_hL": (0.08 + 0.06 * sd, -0.24, 1.53), "_pL": (1, 0.3, -0.6), "_ihR": 0,
                     **arm("R", down=76, fwd=12, elbow=34), **FIST("R"), "head": R(x=4, z=-6 * sd), **E_CLOSED,
                     "_loc": (0, 0, -0.018)})
CLIPS.append(Clip("Manutencao", 90, [
    (0, {}),
    (9, P(TOOL, {"_hR": (-0.17, -0.3, 1.07)})),
    (14, turn(0)), (20, turn(1)), (26, turn(0)), (32, turn(1)), (38, turn(0)), (44, turn(1)),
    (50, {**arm("R", down=76, fwd=12, elbow=34), **FIST("R"), "_loc": (0, 0, -0.005), "spine": R(x=-4), "chest": R(x=-4), "_sq": 1.02}),
    (57, WIPE(-1)), (63, WIPE(1)), (68, WIPE(-1)),
    (76, {**arm("R", down=76, fwd=10, elbow=30), **FIST("R"), "chest": R(x=6), "head": R(x=6), "_loc": (0, 0, -0.03),
          "clavicle.L": R(y=10), "clavicle.R": R(y=-10), **E_HAPPY}),
    (90, {**FIST("R")}, "h"),
], False, hold="mao direita (hand.R): chave de boca; esquerda limpa a testa"))

# ---------------------------------------------------------------- NOTA (evento, 2,2 s): a nota escapa, tenta pegar, desanima
HOLDB = P(arm("R", down=66, fwd=30, elbow=64), wrist("R", 0, 0, -40), hand("R", 40, 0, 30))
CLIPS.append(Clip("Nota", 66, [
    (0, {}),
    (7, P(HOLDB, {"head": R(x=12, z=-6), **E_FOCUS})),
    (12, P(HOLDB, {"head": R(x=-4, z=-8), **arm("R", down=60, fwd=36, elbow=30), **OPEN("R"), **E_SCARED,
                   "_pup": (-0.004, 0.012, 0.5), "_loc": (0, 0.01, -0.03)})),
    (19, {**arm("R", down=-50, fwd=62, elbow=6, clav=-16), **OPEN("R"), **wrist("R", -10), "head": R(x=-20, z=-10),
          "chest": R(x=-8, z=-8), "spine": R(x=-4), "_loc": (-0.02, -0.04, 0.0), "_sq": 1.05, "_tR": 26, "_tL": 10,
          **E_SCARED, "_pup": (-0.006, 0.014, 0.6)}),
    (24, {**arm("R", down=-56, fwd=64, elbow=4, clav=-18), **FIST("R"), "head": R(x=-22, z=-12), "chest": R(x=-8, z=-9),
          "_loc": (-0.024, -0.05, 0.01), "_sq": 1.06, "_tR": 30, "_tL": 14, **E_SCARED, "_pup": (-0.008, 0.016, 0.6)}),
    (31, {**arm("R", down=-62, fwd=50, elbow=8, clav=-18), **OPEN("R"), "head": R(x=-26, z=-16), "chest": R(x=-10, z=-10),
          "_loc": (-0.03, -0.04, 0.02), "_sq": 1.07, "_tR": 34, "_tL": 24, "_eye": (1.1, 1.15, 0.003, 0), "_pup": (-0.01, 0.017, 0.6)}),
    (40, P(SAD, {"head": R(x=20, z=-4), "_loc": (0.0, 0, -0.04), "_sq": 0.97})),
    (45, P(SAD, {"head": R(x=20, z=10)})), (50, P(SAD, {"head": R(x=20, z=-10)})), (55, P(SAD, {"head": R(x=18, z=6)})),
    (60, P(SAD, {"head": R(x=14)}), "h"),
    (66, P(SAD, {"head": R(x=12)}), "h"),
], False, hold="mao direita (hand.R): nota, que escapa por volta do quadro 12 (0,4 s)"))

# ===================================================================== 5) ASSAR
ONLY = A.get("only")
for c in CLIPS:
    if ONLY and c.name not in ONLY.split(","):
        continue
    write(c, eval_clip(c))

sc = bpy.context.scene
sc.render.fps = FPS
ARM.animation_data.action = bpy.data.actions["MB_Parado"]
sc.frame_start, sc.frame_end = 0, 120
for pb in ARM.pose.bones:
    pb.rotation_mode = "QUATERNION"
info_path = A.get("info") or (os.path.join(os.path.dirname(bpy.data.filepath), "acoes_v4.json") if bpy.data.filepath else None)
if info_path:
    json.dump(INFO, open(info_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
if A.get("save"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A["save"]))
print("ANIM V4 OK", len(INFO), "clipes")
