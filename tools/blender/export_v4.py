# Caixa do Corre - Motoboy V4: deixa o boneco leve e exporta o GLB do app.
#   blender -b Motoboy_Caixa_do_Corre_v4.blend --python export_v4.py -- --out ../../www/boneco/motoboy_app.glb [--target 45000]
# O .blend NAO e salvo: o decimate so existe no GLB exportado (o .blend continua em resolucao cheia).
#
# Cada peca tem o "Contorno" (casca invertida preta, deslocada pela normal). Nas pecas densas:
#   1) tira a casca, 2) Decimate (Collapse; simetrico em X no capacete), 3) normais suaves por angulo,
#   4) refaz a casca com a mesma espessura medida da original (copia deslocada + faces invertidas).
import bpy, bmesh, os, sys, json, math, struct
from mathutils import kdtree
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {a[i][2:]: a[i + 1] for i in range(0, len(a) - 1, 2) if a[i].startswith("--")}
OUT = os.path.abspath(opt.get("out", os.path.join(os.path.dirname(bpy.data.filepath), "motoboy_app.glb")))
TARGET = int(opt.get("target", 41500))  # a estimativa fica ~8% abaixo do real -> ~45k vertices no GLB
MIN_BASE = 380        # pecas com menos vertices (sem contorno) que isso ficam como estao
KEEP = 120            # minimo de vertices por peca decimada

ARM = bpy.data.objects["Esqueleto_Motoboy"]
for o in list(bpy.data.objects):  # sobras de previa
    if o.name.startswith(("prev_", "Plane", "CamPrevia")):
        bpy.data.objects.remove(o)
MESHES = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == ARM]


def outline_slot(o):
    for i, s in enumerate(o.material_slots):
        if s.material and s.material.name == "Contorno":
            return i
    return None


def split_info(o):
    ci = outline_slot(o); me = o.data
    base, outl = set(), set()
    for p in me.polygons:
        (outl if p.material_index == ci else base).update(p.vertices)
    return ci, base, outl


def thickness(o, base, outl):
    me = o.data
    kd = kdtree.KDTree(len(base))
    for i in base:
        kd.insert(me.vertices[i].co, i)
    kd.balance()
    ds = sorted(kd.find(me.vertices[i].co)[2] for i in list(outl)[::5])
    return ds[len(ds) // 2]


plan = []
fixed = 0
for o in MESHES:
    ci, base, outl = split_info(o)
    if ci is None or len(base) < MIN_BASE or not outl:
        fixed += len(o.data.vertices); continue
    plan.append((o, ci, len(base), thickness(o, base, outl)))

# razao: total ~ fixos + 2 x (base decimada) x 1.08 (vertices repartidos nas quinas)
dense = sum(b for _, _, b, _ in plan)
r = max(0.05, min(1.0, (TARGET - fixed) / (2.16 * dense)))
print("fixos", fixed, "densos(base)", dense, "razao", round(r, 3))


def ratio_for(name, b):
    rr = r * (0.55 if name.startswith("Logo") else 1.0)   # o logo e minusculo na tela
    return max(KEEP / b, min(1.0, rr))


bpy.context.view_layer.objects.active = ARM
for o, ci, b, t in plan:
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    # 1) tira a casca (e guarda a superficie original pra conferir a orientacao das faces depois)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == ci], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.normal_update()
    ref = BVHTree.FromBMesh(bm)
    bm.to_mesh(o.data); bm.free()
    # 2) decimate
    m = o.modifiers.new("dec", "DECIMATE"); m.decimate_type = "COLLAPSE"; m.ratio = ratio_for(o.name, b)
    if o.name.startswith(("Cap_", "Capacete")):
        m.use_symmetry = True; m.symmetry_axis = "X"
    bpy.ops.object.modifier_move_to_index(modifier="dec", index=0)
    bpy.ops.object.modifier_apply(modifier="dec")
    # 3) normais
    if o.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(40))
    # 4) refaz a casca
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
    flipped = 0
    for f in bm.faces:  # o collapse as vezes vira uma face; sem isso a casca dela aparece por cima
        hit = ref.find_nearest(f.calc_center_median())
        if hit[1] is not None and f.normal.dot(hit[1]) < 0:
            f.normal_flip(); flipped += 1
    bm.normal_update()
    faces = list(bm.faces)
    nrm = {v: v.normal.copy() for v in bm.verts}
    res = bmesh.ops.duplicate(bm, geom=faces)
    vmap = res["vert_map"]
    for v_old, v_new in vmap.items():
        if isinstance(v_old, bmesh.types.BMVert) and v_old in nrm:
            v_new.co = v_old.co + nrm[v_old] * t
    newf = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
    bmesh.ops.reverse_faces(bm, faces=newf)
    for f in newf:
        f.material_index = ci; f.smooth = True
    bm.to_mesh(o.data); bm.free()
    o.data.update()
    print("  %-26s base %5d -> %5d  (contorno %.4f, %d faces desviradas)" % (o.name, b, len(o.data.vertices) // 2, t, flipped))

ARM.animation_data.action = bpy.data.actions["MB_Parado"]
if bpy.data.actions["MB_Parado"].slots:
    ARM.animation_data.action_slot = bpy.data.actions["MB_Parado"].slots[0]
bpy.context.scene.frame_set(0)
for x in bpy.context.view_layer.objects:
    x.select_set(x == ARM or x in MESHES)
bpy.context.view_layer.objects.active = ARM
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format="GLB", use_selection=True,
    export_texcoords=False, export_normals=True, export_tangents=False,
    export_materials="EXPORT", export_skins=True, export_all_influences=False,
    export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=False, export_frame_step=1,
    # sem amostragem forcada: so os canais que o anim_v4 gravou (as chaves ja sao quadro a quadro, lineares)
    export_optimize_animation_size=True, export_morph=False, export_apply=False, export_yup=True)

# conferencia: le o JSON do GLB
with open(OUT, "rb") as fh:
    data = fh.read()
ln = struct.unpack_from("<I", data, 12)[0]
js = json.loads(data[20:20 + ln])
verts = sum(js["accessors"][p["attributes"]["POSITION"]]["count"] for m in js["meshes"] for p in m["primitives"])
anims = {an["name"]: round(max(js["accessors"][s["input"]]["max"][0] for s in an["samplers"]), 3) for an in js.get("animations", [])}
joints = [js["nodes"][j]["name"] for j in js["skins"][0]["joints"]]
rep = {"arquivo": OUT, "MB": round(len(data) / 1e6, 2), "vertices": verts, "clipes_s": anims, "ossos": joints}
print("EXPORT V4", json.dumps(rep, ensure_ascii=False))
json.dump(rep, open(os.path.join(os.path.dirname(bpy.data.filepath), "export_v4_relatorio.json"), "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)
